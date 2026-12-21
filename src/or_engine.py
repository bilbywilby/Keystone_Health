#!/usr/bin/env python3
"""Orchestration engine, statutory audit rules, and ClaimsRegistrySchema.

Evaluates tokenized :class:`src.schema.ClaimRecord` instances against:
- Pennsylvania 4-year contract Statute of Limitations (42 Pa.C.S. § 5525(a))
- Fair Debt Collection Practices Act / CFPB Reg F (15 U.S.C. § 1692g, 12 CFR § 1006.14)
- Pennsylvania Fair Credit Extension Uniformity Act (73 P.S. § 2270.4)
- No Surprises Act emergency / OON balance-billing protections (45 CFR §§ 149.30, 149.410)
- IRS § 501(r)(6) nonprofit hospital ECA moratorium & notice rules (26 CFR § 1.501(r)-6)

Maps audit findings into :class:`ClaimsRegistrySchema` without retaining raw PII.
This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from datetime import date, timedelta
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any

from src.schema import (
    ClaimRecord,
    ClaimType,
    CollectorType,
    NetworkStatus,
    PiiSanitizer,
    SolProfile,
)

try:  # Optional Pydantic v2 support; stdlib fallback preserves identical API.
    from pydantic import BaseModel, Field, field_validator

    HAS_PYDANTIC = True
except ImportError:  # pragma: no cover - exercised when pydantic is absent
    HAS_PYDANTIC = False
    BaseModel = None  # type: ignore[assignment, misc]


class CollectorTrack(str, Enum):
    TRACK_A = "TRACK_A"  # 3rd-party debt collector (FDCPA / Reg F)
    TRACK_B = "TRACK_B"  # 1st-party creditor / hospital / non-collection EOB


class NoticeTemplateCode(str, Enum):
    TEMPLATE_A1 = "TEMPLATE_A1"  # FDCPA 15 U.S.C. § 1692g (+30d)
    TEMPLATE_A2 = "TEMPLATE_A2"  # PA FCEUA 73 P.S. § 2270.4 (+30d)
    TEMPLATE_B = "TEMPLATE_B"    # 42 Pa.C.S. § 5525(a) time-barred (+14d)
    TEMPLATE_C = "TEMPLATE_C"    # No Surprises Act 45 CFR § 149.30/149.410 (+30d)
    TEMPLATE_D = "TEMPLATE_D"    # IRC § 501(r)(6) ECA moratorium (+120d)


class ClaimStatus(str, Enum):
    PENDING_DISPATCH = "PENDING_DISPATCH"
    DISPATCHED = "DISPATCHED"
    RESPONDED = "RESPONDED"
    RESOLVED = "RESOLVED"
    QUARANTINED = "QUARANTINED"


class FindingSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    INFO = "INFO"


_SEVERITY_RANK: dict[FindingSeverity, int] = {
    FindingSeverity.CRITICAL: 4,
    FindingSeverity.HIGH: 3,
    FindingSeverity.MEDIUM: 2,
    FindingSeverity.INFO: 1,
}

STATUTORY_DEADLINE_DAYS: dict[NoticeTemplateCode, int] = {
    NoticeTemplateCode.TEMPLATE_A1: 30,
    NoticeTemplateCode.TEMPLATE_A2: 30,
    NoticeTemplateCode.TEMPLATE_B: 14,
    NoticeTemplateCode.TEMPLATE_C: 30,
    NoticeTemplateCode.TEMPLATE_D: 120,
}

PA_CONTRACT_SOL_YEARS = 4
MIN_501R_POST_DISCHARGE_DAYS = 120
MIN_501R_ECA_NOTICE_DAYS = 30
REG_F_7DAY_CONTACT_CAP = 7


def calculate_response_deadline(
    template_code: NoticeTemplateCode, submission_date: date
) -> date:
    """Return statutory response deadline from template code and submission date."""
    days = STATUTORY_DEADLINE_DAYS[template_code]
    return submission_date + timedelta(days=days)


def _add_years_safe(start: date, years: int) -> date:
    """Add calendar years, clamping Feb 29 to Feb 28 in non-leap years."""
    target_year = start.year + years
    try:
        return start.replace(year=target_year)
    except ValueError:
        return date(target_year, 2, 28)


@dataclass(frozen=True, slots=True)
class SolEvaluation:
    """Result of Pennsylvania 42 Pa.C.S. § 5525(a) statute-of-limitations calculation."""

    base_date: date
    effective_start_date: date
    tolling_days_applied: int
    revived: bool
    sol_deadline: date
    expired: bool
    as_of_date: date

    def to_dict(self) -> dict[str, Any]:
        return {
            "base_date": self.base_date.isoformat(),
            "effective_start_date": self.effective_start_date.isoformat(),
            "tolling_days_applied": self.tolling_days_applied,
            "revived": self.revived,
            "sol_deadline": self.sol_deadline.isoformat(),
            "expired": self.expired,
            "as_of_date": self.as_of_date.isoformat(),
        }


def evaluate_pa_sol(
    sol: SolProfile,
    fallback_date: date,
    *,
    as_of_date: date | None = None,
) -> SolEvaluation:
    """Evaluate 4-year PA contract SOL with tolling and revival adjustments.

    Revival events (e.g. written acknowledgment or partial payment) occurring on
    or before ``as_of_date`` reset the 4-year clock from the latest revival date;
    only tolling events on or after the active clock start extend the deadline.
    """
    check_date = as_of_date or date.today()
    base_date = sol.accrual_date or sol.breach_date or sol.contract_date or fallback_date

    valid_revivals = [ev.date for ev in sol.revival_events if ev.date <= check_date]
    if valid_revivals:
        effective_start = max(valid_revivals)
        revived = True
    else:
        effective_start = base_date
        revived = False

    tolling_days = sum(
        ev.days
        for ev in sol.tolling_events
        if effective_start <= ev.date <= check_date
    )

    deadline = _add_years_safe(effective_start, PA_CONTRACT_SOL_YEARS) + timedelta(
        days=tolling_days
    )
    return SolEvaluation(
        base_date=base_date,
        effective_start_date=effective_start,
        tolling_days_applied=tolling_days,
        revived=revived,
        sol_deadline=deadline,
        expired=check_date > deadline,
        as_of_date=check_date,
    )


@dataclass(frozen=True, slots=True)
class AuditFinding:
    rule_id: str
    severity: FindingSeverity
    statute: str
    summary: str
    template_code: NoticeTemplateCode

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "statute": self.statute,
            "summary": self.summary,
            "template_code": self.template_code.value,
        }


@dataclass(frozen=True, slots=True)
class AuditReport:
    claim_id: str
    audit_date: date
    collector_track: CollectorTrack
    sol: SolEvaluation
    findings: tuple[AuditFinding, ...]
    primary_finding: AuditFinding
    recommended_template: NoticeTemplateCode
    response_deadline: date

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "audit_date": self.audit_date.isoformat(),
            "collector_track": self.collector_track.value,
            "sol": self.sol.to_dict(),
            "findings": [f.to_dict() for f in self.findings],
            "primary_finding": self.primary_finding.to_dict(),
            "recommended_template": self.recommended_template.value,
            "response_deadline": self.response_deadline.isoformat(),
        }


if HAS_PYDANTIC:

    class ClaimsRegistrySchema(BaseModel):
        """Pydantic v2 schema bridging audit findings to downstream exports."""

        claim_id: str = Field(..., description="Immutable unique intake identifier")
        patient_pseudonym: str = Field(
            ..., description="Salted HMAC-SHA256 pseudonym token"
        )
        facility_name: str = Field(
            ..., description="Hospital, provider, or collection agency name"
        )
        collector_track: CollectorTrack = Field(
            ..., description="TRACK_A (3rd-Party) vs TRACK_B (1st-Party)"
        )
        template_code: NoticeTemplateCode = Field(
            ..., description="Assigned dispute notice code"
        )
        submission_date: date = Field(
            default_factory=date.today, description="Audit generation date"
        )
        status: ClaimStatus = Field(
            default=ClaimStatus.PENDING_DISPATCH,
            description="Filing lifecycle state",
        )
        certified_mail_no: str = Field(
            ..., description="Formatted USPS tracking placeholder"
        )
        response_deadline: date = Field(
            ..., description="Calculated statutory response deadline"
        )
        billed_amount: float = Field(..., ge=0.0, description="Total billed charge")
        allowed_amount: float = Field(
            ..., ge=0.0, description="Allowable cost-sharing amount"
        )
        primary_finding_rule: str = Field(
            ..., description="Highest-severity statutory violation flag"
        )
        content_url: str = Field(
            ..., description="Export path or URL to dispute notice package"
        )

        @field_validator("patient_pseudonym")
        @classmethod
        def validate_pseudonym(cls, v: str) -> str:
            if not v.startswith("PSEUDO_"):
                raise ValueError(f"Unsanitized patient identifier detected: '{v}'")
            return v

else:

    @dataclass(frozen=True)
    class ClaimsRegistrySchema:  # type: ignore[no-redef]
        """Stdlib-compatible ClaimsRegistrySchema with strict validation."""

        claim_id: str
        patient_pseudonym: str
        facility_name: str
        collector_track: CollectorTrack
        template_code: NoticeTemplateCode
        certified_mail_no: str
        response_deadline: date
        billed_amount: float
        allowed_amount: float
        primary_finding_rule: str
        content_url: str
        submission_date: date = date.today()
        status: ClaimStatus = ClaimStatus.PENDING_DISPATCH

        def __post_init__(self) -> None:
            if not isinstance(self.claim_id, str) or not self.claim_id.strip():
                raise ValueError("claim_id must be a non-empty string")
            object.__setattr__(
                self, "patient_pseudonym", self.validate_pseudonym(self.patient_pseudonym)
            )
            if not isinstance(self.facility_name, str) or not self.facility_name.strip():
                raise ValueError("facility_name must be a non-empty string")
            object.__setattr__(
                self, "collector_track", CollectorTrack(self.collector_track)
            )
            object.__setattr__(
                self, "template_code", NoticeTemplateCode(self.template_code)
            )
            object.__setattr__(self, "status", ClaimStatus(self.status))
            if isinstance(self.submission_date, str):
                object.__setattr__(
                    self, "submission_date", date.fromisoformat(self.submission_date)
                )
            if isinstance(self.response_deadline, str):
                object.__setattr__(
                    self, "response_deadline", date.fromisoformat(self.response_deadline)
                )
            billed = float(self.billed_amount)
            allowed = float(self.allowed_amount)
            if billed < 0.0:
                raise ValueError("billed_amount must be >= 0.0")
            if allowed < 0.0:
                raise ValueError("allowed_amount must be >= 0.0")
            object.__setattr__(self, "billed_amount", billed)
            object.__setattr__(self, "allowed_amount", allowed)

        @classmethod
        def validate_pseudonym(cls, v: str) -> str:
            if not isinstance(v, str) or not v.startswith("PSEUDO_"):
                raise ValueError(f"Unsanitized patient identifier detected: '{v}'")
            return v

        @classmethod
        def model_validate(cls, data: Mapping[str, Any]) -> "ClaimsRegistrySchema":
            return cls(**data)

        def model_dump(self, *, mode: str = "python") -> dict[str, Any]:
            raw = asdict(self)
            if mode == "json":
                raw["collector_track"] = self.collector_track.value
                raw["template_code"] = self.template_code.value
                raw["status"] = self.status.value
                raw["submission_date"] = self.submission_date.isoformat()
                raw["response_deadline"] = self.response_deadline.isoformat()
            return raw

        def model_dump_json(self) -> str:
            return json.dumps(self.model_dump(mode="json"), sort_keys=True)

        @classmethod
        def field_names(cls) -> tuple[str, ...]:
            return tuple(f.name for f in fields(cls))


def schema_to_json_dict(record: ClaimsRegistrySchema) -> dict[str, Any]:
    """Serialize a ClaimsRegistrySchema to a JSON-friendly dictionary."""
    if HAS_PYDANTIC:
        return record.model_dump(mode="json")  # type: ignore[call-arg]
    return record.model_dump(mode="json")


def _pseudonym_from_claim(claim: ClaimRecord) -> str:
    digest = claim.subject.join_key.split(":")[-1]
    return f"PSEUDO_{digest[:24]}"


class OrEngine:
    """Orchestrates statutory claim auditing and registry schema mapping."""

    @staticmethod
    def resolve_collector_track(claim: ClaimRecord) -> CollectorTrack:
        if claim.collection.collector_type == CollectorType.THIRD_PARTY:
            return CollectorTrack.TRACK_A
        return CollectorTrack.TRACK_B

    def audit_claim(
        self,
        claim: ClaimRecord,
        *,
        as_of_date: date | None = None,
    ) -> AuditReport:
        audit_date = as_of_date or date.today()
        track = self.resolve_collector_track(claim)
        sol_eval = evaluate_pa_sol(
            claim.sol, claim.service_date, as_of_date=audit_date
        )
        findings: list[AuditFinding] = []

        # 1. Pennsylvania 4-year Statute of Limitations (42 Pa.C.S. § 5525(a))
        is_collection_context = (
            claim.claim_type == ClaimType.COLLECTION_LETTER
            or claim.collection.collector_type != CollectorType.NONE
        )
        if sol_eval.expired and is_collection_context:
            findings.append(
                AuditFinding(
                    rule_id="PA-SOL-5525",
                    severity=FindingSeverity.CRITICAL,
                    statute="42 Pa.C.S. § 5525(a)",
                    summary=(
                        f"Collection attempted after 4-year SOL deadline "
                        f"({sol_eval.sol_deadline.isoformat()})."
                    ),
                    template_code=NoticeTemplateCode.TEMPLATE_B,
                )
            )

        # 2. No Surprises Act OON / Emergency Balance Billing (45 CFR §§ 149.30, 149.410)
        balance_billed = claim.billing.balance_billed or Decimal("0.00")
        in_net_cs = claim.billing.in_network_cost_sharing
        pat_resp = claim.billing.patient_responsibility
        exceeds_in_net_cs = (
            in_net_cs is not None and pat_resp is not None and pat_resp > in_net_cs
        )
        oon_at_in_net_facility = (
            claim.facility_network == NetworkStatus.IN_NETWORK
            and claim.provider_network == NetworkStatus.OUT_OF_NETWORK
        )
        if (claim.emergency or oon_at_in_net_facility) and (
            balance_billed > Decimal("0.00") or exceeds_in_net_cs
        ):
            findings.append(
                AuditFinding(
                    rule_id="NSA-149-410",
                    severity=FindingSeverity.CRITICAL,
                    statute="45 C.F.R. §§ 149.30, 149.410",
                    summary=(
                        f"Prohibited balance billing (${balance_billed}) or excess "
                        "cost-sharing on emergency/OON-at-in-network-facility claim."
                    ),
                    template_code=NoticeTemplateCode.TEMPLATE_C,
                )
            )

        # 3. IRC § 501(r)(6) Nonprofit Hospital ECA Moratorium & Notice
        fa = claim.financial_assistance
        if fa.nonprofit_hospital and fa.eca_start_date is not None:
            post_discharge_base = (
                claim.first_post_discharge_bill_date or claim.first_billing_date
            )
            eca_reasons: list[str] = []
            if post_discharge_base is not None:
                days_since_bill = (fa.eca_start_date - post_discharge_base).days
                if days_since_bill < MIN_501R_POST_DISCHARGE_DAYS:
                    eca_reasons.append(
                        f"ECA initiated {days_since_bill}d after first post-discharge bill (<120d)"
                    )
            if fa.eca_notice_date is not None:
                notice_days = (fa.eca_start_date - fa.eca_notice_date).days
                if notice_days < MIN_501R_ECA_NOTICE_DAYS:
                    eca_reasons.append(
                        f"ECA initiated {notice_days}d after written ECA notice (<30d)"
                    )
            if (
                fa.fap_screening_date is not None
                and fa.eca_start_date < fa.fap_screening_date
            ):
                eca_reasons.append(
                    "ECA initiated before FAP eligibility screening date"
                )
            if eca_reasons:
                findings.append(
                    AuditFinding(
                        rule_id="IRC-501R-6",
                        severity=FindingSeverity.CRITICAL,
                        statute="IRC § 501(r)(6); 26 C.F.R. § 1.501(r)-6",
                        summary="; ".join(eca_reasons) + ".",
                        template_code=NoticeTemplateCode.TEMPLATE_D,
                    )
                )

        # 4. FDCPA / CFPB Reg F (3rd-party collector)
        col = claim.collection
        if col.collector_type == CollectorType.THIRD_PARTY:
            fdcpa_issues: list[str] = []
            if col.validation_notice_compliant is False:
                fdcpa_issues.append("non-compliant validation notice")
            if (
                col.contacts_last_7_days is not None
                and col.contacts_last_7_days > REG_F_7DAY_CONTACT_CAP
            ):
                fdcpa_issues.append(
                    f"{col.contacts_last_7_days} contacts in 7 days (>7 cap)"
                )
            if col.cease_request_date is not None and col.last_activity_date is not None:
                if col.last_activity_date > col.cease_request_date:
                    fdcpa_issues.append("contact continued after cease-and-desist date")
            if fdcpa_issues:
                findings.append(
                    AuditFinding(
                        rule_id="FDCPA-1692G",
                        severity=FindingSeverity.HIGH,
                        statute="15 U.S.C. § 1692g; 12 C.F.R. § 1006.14",
                        summary="Third-party collector violation: " + ", ".join(fdcpa_issues) + ".",
                        template_code=NoticeTemplateCode.TEMPLATE_A1,
                    )
                )

        # 5. PA FCEUA (1st-party creditor fallback)
        if col.collector_type == CollectorType.CREDITOR and not findings:
            findings.append(
                AuditFinding(
                    rule_id="PA-FCEUA-2270",
                    severity=FindingSeverity.MEDIUM,
                    statute="73 P.S. § 2270.4",
                    summary="First-party creditor collection requires itemization & FCEUA audit.",
                    template_code=NoticeTemplateCode.TEMPLATE_A2,
                )
            )

        if not findings:
            default_template = (
                NoticeTemplateCode.TEMPLATE_A1
                if track == CollectorTrack.TRACK_A
                else NoticeTemplateCode.TEMPLATE_A2
            )
            findings.append(
                AuditFinding(
                    rule_id="AUDIT-CLEAR",
                    severity=FindingSeverity.INFO,
                    statute="N/A",
                    summary="No statutory violation triggered under active ruleset.",
                    template_code=default_template,
                )
            )

        # Sort highest severity first while preserving deterministic rule priority.
        ranked = sorted(
            findings,
            key=lambda item: _SEVERITY_RANK[item.severity],
            reverse=True,
        )
        primary = ranked[0]
        template = primary.template_code
        deadline = calculate_response_deadline(template, audit_date)

        return AuditReport(
            claim_id=claim.claim_id,
            audit_date=audit_date,
            collector_track=track,
            sol=sol_eval,
            findings=tuple(ranked),
            primary_finding=primary,
            recommended_template=template,
            response_deadline=deadline,
        )

    def map_claim(
        self,
        claim: ClaimRecord,
        report: AuditReport,
        *,
        content_url: str | None = None,
        status: ClaimStatus = ClaimStatus.PENDING_DISPATCH,
    ) -> ClaimsRegistrySchema:
        """Map a tokenized ClaimRecord + AuditReport into ClaimsRegistrySchema."""
        facility = (
            claim.facility_name
            or claim.provider_name
            or claim.payer_name
            or "Unknown Facility"
        )
        billed = float(claim.billing.total_charge)
        allowed_decimal = (
            claim.billing.in_network_cost_sharing
            if claim.billing.in_network_cost_sharing is not None
            else (
                claim.billing.allowed_amount
                if claim.billing.allowed_amount is not None
                else Decimal("0.00")
            )
        )
        allowed = float(allowed_decimal)
        export_ref = content_url or f"data/export/{claim.claim_id}_export.json"

        return ClaimsRegistrySchema(
            claim_id=claim.claim_id,
            patient_pseudonym=_pseudonym_from_claim(claim),
            facility_name=facility,
            collector_track=report.collector_track,
            template_code=report.recommended_template,
            submission_date=report.audit_date,
            status=status,
            certified_mail_no=f"USPS-PEND-{claim.claim_id}",
            response_deadline=report.response_deadline,
            billed_amount=billed,
            allowed_amount=allowed,
            primary_finding_rule=report.primary_finding.rule_id,
            content_url=export_ref,
        )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.or_engine",
        description="Audit tokenized or raw claims and map to ClaimsRegistrySchema.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        nargs="+",
        required=True,
        help="One or more claim JSON files.",
    )
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=None,
        help="Override audit evaluation date (YYYY-MM-DD).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    engine = OrEngine()
    sanitizer: PiiSanitizer | None = None
    try:
        sanitizer = PiiSanitizer.from_env()
    except Exception:
        sanitizer = None

    results: list[dict[str, Any]] = []
    for path in args.input:
        payload = json.loads(path.read_text(encoding="utf-8"))
        claim = ClaimRecord.from_dict(payload, sanitizer)
        report = engine.audit_claim(claim, as_of_date=args.as_of)
        registry = engine.map_claim(claim, report)
        results.append(
            {
                "audit": report.to_dict(),
                "registry": schema_to_json_dict(registry),
            }
        )
    sys.stdout.write(json.dumps(results, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
