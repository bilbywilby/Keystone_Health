#!/usr/bin/env python3
"""Human-readable forensic audit report CLI for Keystone Health claims.

Renders a deterministic markdown (or plain-text) summary for one or more claim
files by composing existing building blocks:

    intake -> salted HMAC-SHA256 pseudonymization -> OrEngine audit
           -> per-claim findings + recommended dispute-notice template

Only non-PII data reaches the output: internal claim IDs, pseudonymous tokens,
dates, monetary amounts, facility/provider names, and statutory text.  Raw
patient identifiers are never rendered, logged, or echoed in error messages.

CLI usage::

    KEYSTONE_PII_HMAC_KEY=... KEYSTONE_PII_HMAC_SALT=... \
        python3 -m src.audit_report_cli --input fixtures/claims/*.json

    python3 -m src.audit_report_cli --input tokenized.json --format text \
        --as-of 2026-12-11 --output report.md

    python3 -m src.audit_report_cli --input fixtures/claims/*.json \
        --summary-only --fail-on-critical

A triage summary is placed first (counts, severity-ranked claim queue, and
quick links), followed by one detailed section per claim.  Each finding carries
plain-language guidance so a non-specialist can act on it.  Exit codes are
``0`` success, ``2`` input/config error, and ``3`` critical finding present
when ``--fail-on-critical`` is set.

This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any

from src.advocacy_v1_letter_gen import AdvocacyLetterError, LetterContext
from src.or_engine import (
    STATUTORY_DEADLINE_DAYS,
    AuditFinding,
    AuditReport,
    NoticeTemplateCode,
    OrEngine,
)
from src.ledger_dedup import compact_jsonl_ledger
from src.schema import (
    ClaimRecord,
    ClaimSchemaError,
    NetworkStatus,
    PiiSanitizer,
    SanitizerConfigError,
)

__all__ = [
    "DISCLAIMER",
    "EXIT_CRITICAL",
    "EXIT_ERROR",
    "EXIT_NOTICE_BLOCKED",
    "EXIT_OK",
    "EXIT_OVERWRITE_BLOCKED",
    "EXIT_EXPORT_FAILED",
    "ClaimGroupSummary",
    "FindingSeverityLevel",
    "NoticeReadinessResult",
    "ReportCliError",
    "ReportFormat",
    "RULE_GUIDANCE",
    "TEMPLATE_DETAILS",
    "main",
    "NOTICE_BODIES",
    "evaluate_notice_readiness",
    "filter_report_findings",
    "group_claims_by_entity",
    "render_group_summaries",
    "render_json",
    "render_jsonl",
    "render_report",
    "render_triage_csv",
    "render_triage_summary",
    "resolve_input_paths",
]

DISCLAIMER = "Informational audit summary only; not legal advice."

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_CRITICAL = 3
EXIT_NOTICE_BLOCKED = 4
EXIT_OVERWRITE_BLOCKED = 5
EXIT_EXPORT_FAILED = 6


class ReportCliError(ValueError):
    """A report CLI input or output setting failed validation."""


class ReportFormat(str, Enum):
    MARKDOWN = "markdown"
    TEXT = "text"
    JSON = "json"
    JSONL = "jsonl"


class FindingSeverityLevel(str, Enum):
    INFO = "INFO"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


# Shared by triage ordering and severity filtering.
_SEVERITY_RANK: dict[str, int] = {
    FindingSeverityLevel.INFO.value: 1,
    FindingSeverityLevel.MEDIUM.value: 2,
    FindingSeverityLevel.HIGH.value: 3,
    FindingSeverityLevel.CRITICAL.value: 4,
}


@dataclass(frozen=True, slots=True)
class TemplateDetail:
    title: str
    action: str


TEMPLATE_DETAILS: dict[NoticeTemplateCode, TemplateDetail] = {
    NoticeTemplateCode.TEMPLATE_A1: TemplateDetail(
        "FDCPA / Reg F validation response",
        "Send a written dispute and request debt validation; pause collection "
        "activity pending verification (15 U.S.C. § 1692g; 12 C.F.R. § 1006.14).",
    ),
    NoticeTemplateCode.TEMPLATE_A2: TemplateDetail(
        "PA FCEUA itemization demand",
        "Demand itemization of the debt and an FCEUA compliance review before "
        "further collection activity (73 P.S. § 2270.4).",
    ),
    NoticeTemplateCode.TEMPLATE_B: TemplateDetail(
        "PA time-barred debt notice",
        "Assert the four-year limitations bar and demand cessation of collection "
        "on the time-barred claim (42 Pa.C.S. § 5525(a)).",
    ),
    NoticeTemplateCode.TEMPLATE_C: TemplateDetail(
        "No Surprises Act balance-billing dispute",
        "Dispute the balance bill or excess cost-sharing through the applicable "
        "NSA patient-provider dispute resolution process "
        "(45 C.F.R. §§ 149.30, 149.410).",
    ),
    NoticeTemplateCode.TEMPLATE_D: TemplateDetail(
        "IRC § 501(r)(6) ECA moratorium notice",
        "Notify the facility that extraordinary collection action is prohibited "
        "before FAP determination and before the 120-day post-discharge "
        "moratorium has elapsed (IRC § 501(r)(6)).",
    ),
}

# Plain-language translation of each engine rule for a human reviewer.  The
# text is advisory and deliberately avoids restating patient data.  Keys cover
# every rule_id emitted by OrEngine; unknown rules fall back to generic text.
RULE_GUIDANCE: dict[str, tuple[str, str]] = {
    "PA-SOL-5525": (
        "Collection on this account appears to fall outside Pennsylvania's "
        "four-year contract limitations window.",
        "Send a written notice asserting the limitations bar and demand that "
        "collection cease. Avoid a partial payment or written acknowledgment, "
        "either of which can restart the clock.",
    ),
    "NSA-149-410": (
        "A balance bill or excess cost-sharing was charged in a situation where "
        "federal surprise-billing protections apply.",
        "Dispute the charge through the applicable No Surprises Act "
        "patient-provider dispute resolution process and request an itemized "
        "explanation of the billed amount.",
    ),
    "IRC-501R-6": (
        "A nonprofit hospital started extraordinary collection activity before "
        "finishing financial-assistance screening or before the required "
        "moratorium ended.",
        "Notify the facility that collection is prohibited at this stage and "
        "request FAP screening plus a written eligibility determination.",
    ),
    "FDCPA-1692G": (
        "A third-party collector appears to have breached validation-notice or "
        "contact-frequency requirements.",
        "Request validation in writing, dispute the debt, and demand that "
        "contact stop except as the law permits while validation is pending.",
    ),
    "PA-FCEUA-2270": (
        "First-party collection activity triggers Pennsylvania's fairness and "
        "itemization requirements.",
        "Request an itemized statement and a written explanation of how the "
        "amount claimed was calculated.",
    ),
    "AUDIT-CLEAR": (
        "No violation was triggered by the active ruleset for this claim.",
        "Retain the record and monitor for new collection activity; rerun the "
        "audit if circumstances change.",
    ),
}

_GENERIC_GUIDANCE = (
    "A potential compliance issue was flagged for review.",
    "Review the cited authority and the supporting claim record before acting.",
)

# Distinct operative paragraphs for each notice type.  Placeholders are filled
# only with non-PII values assembled by _render_notice(); the text is advisory
# and must be reviewed by a qualified person before it is sent.
NOTICE_BODIES: dict[NoticeTemplateCode, str] = {
    NoticeTemplateCode.TEMPLATE_A1: (
        "I dispute the debt identified above and request validation under "
        "15 U.S.C. § 1692g and 12 C.F.R. § 1006.14. Please provide the name "
        "and address of the original creditor, the amount claimed, and any "
        "contract or judgment supporting the debt. Until validation is mailed "
        "to me, please cease collection activity on this account."
    ),
    NoticeTemplateCode.TEMPLATE_A2: (
        "Please provide an itemized statement showing the nature and amount of "
        "each charge that makes up the balance above, with the date each "
        "service was rendered and who authorized it. Pennsylvania's Fair Credit "
        "Extension Uniformity Act requires accurate itemization before further "
        "collection activity."
    ),
    NoticeTemplateCode.TEMPLATE_B: (
        "This account appears to be time-barred under 42 Pa.C.S. § 5525(a); the "
        "limitations deadline shown above has passed. Please confirm in writing "
        "that collection activity has ceased and that no further contact will "
        "be made. I do not acknowledge any obligation to pay this debt."
    ),
    NoticeTemplateCode.TEMPLATE_C: (
        "I dispute the balance bill and/or excess cost-sharing shown above. "
        "The charges arose in a context protected by the No Surprises Act "
        "(45 C.F.R. §§ 149.30, 149.410). Please submit the claim to the "
        "applicable health plan or begin the patient-provider dispute resolution "
        "process, and provide an itemized explanation of the disputed amount."
    ),
    NoticeTemplateCode.TEMPLATE_D: (
        "I request financial assistance screening and a written eligibility "
        "determination for this account. Under IRC § 501(r)(6), a nonprofit "
        "hospital may not begin extraordinary collection activity before a "
        "financial assistance determination is completed or before the 120-day "
        "post-discharge moratorium has elapsed. Please cease collection activity "
        "while this request is reviewed."
    ),
}

@dataclass(frozen=True, slots=True)
class NoticeReadinessResult:
    """Pre-send validation state for a recommended dispute notice."""

    ready: bool
    template_code: str
    blockers: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "ready": self.ready,
            "template_code": self.template_code,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
        }


def _has_positive_amount(value: Any) -> bool:
    if value is None:
        return False
    try:
        return Decimal(str(value)) > Decimal("0")
    except (ValueError, TypeError):
        return False


def _has_non_negative_amount(value: Any) -> bool:
    if value is None:
        return False
    try:
        return Decimal(str(value)) >= Decimal("0")
    except (ValueError, TypeError):
        return False


def evaluate_notice_readiness(
    claim: ClaimRecord,
    report: AuditReport,
    *,
    as_of: date,
) -> NoticeReadinessResult:
    """Check dates, amounts, and statutory prerequisites before dispatch.

    Blockers are missing core facts that would make a notice defective.
    Warnings are contextual gaps that weaken evidentiary leverage but do not
    block the draft.  Messages contain no patient identifiers.
    """
    template = report.recommended_template
    template_code = template.value
    blockers: list[str] = []
    warnings: list[str] = []

    if not claim.claim_id:
        blockers.append("Missing tokenized claim_id reference.")
    if claim.service_date is None:
        blockers.append("Missing date of service (service_date).")
    elif claim.service_date > as_of:
        blockers.append(
            "Date of service "
            f"({claim.service_date.isoformat()}) is in the future relative to as_of "
            f"({as_of.isoformat()})."
        )
    if not (
        _has_positive_amount(claim.billing.total_charge)
        or _has_positive_amount(claim.billing.balance_billed)
    ):
        blockers.append(
            "Missing positive disputed dollar figure (total_charge or balance_billed)."
        )

    if template == NoticeTemplateCode.TEMPLATE_A1:
        if report.collector_track.value != "TRACK_A":
            blockers.append(
                "FDCPA validation applies only to third-party collectors (TRACK_A), "
                "not first-party creditors."
            )
        notice_at = (
            claim.collection.first_contact_at or claim.collection.validation_notice_sent_at
        )
        if notice_at is None:
            warnings.append(
                "Missing initial written collection notice date; cannot confirm the "
                "30-day validation window."
            )
        else:
            elapsed = (as_of - notice_at.date()).days
            if elapsed > 30:
                warnings.append(
                    f"More than 30 days ({elapsed}d) elapsed since the initial "
                    "collection notice; the automatic validation pause has ended."
                )

    elif template == NoticeTemplateCode.TEMPLATE_A2:
        if not (claim.provider_npi or claim.facility_npi):
            warnings.append(
                "Missing tokenized provider/facility NPI for the billing ledger lookup."
            )
        if claim.billing.allowed_amount is None:
            warnings.append(
                "No insurer EOB/allowed amount recorded; request an itemized "
                "statement with CPT/HCPCS codes."
            )

    elif template == NoticeTemplateCode.TEMPLATE_B:
        last_activity = claim.collection.last_activity_date or claim.service_date
        if last_activity is None:
            blockers.append(
                "Missing both service_date and last_activity_date; cannot establish "
                "the four-year accrual date."
            )
        elif not report.sol.expired:
            blockers.append(
                "Statute of limitations has not expired; a time-barred notice would "
                "be unsupported (42 Pa.C.S. § 5525(a))."
            )
        if claim.collection.last_activity_date is None and claim.service_date is not None:
            warnings.append(
                "No last_activity_date recorded; accrual relies on service_date "
                "(verify that no partial payment restarted the clock)."
            )

    elif template == NoticeTemplateCode.TEMPLATE_C:
        oon_at_in_network = (
            claim.facility_network == NetworkStatus.IN_NETWORK
            and claim.provider_network == NetworkStatus.OUT_OF_NETWORK
        )
        if not (claim.emergency or oon_at_in_network):
            blockers.append(
                "NSA protections require emergency care (45 C.F.R. § 149.410) or "
                "out-of-network care at an in-network facility (§ 149.420)."
            )
        if claim.billing.in_network_cost_sharing is None:
            warnings.append(
                "Missing insurer-calculated in-network cost-sharing amount; attach "
                "the EOB to anchor the cap."
            )
        warnings.append(
            "No notice-and-consent waiver status recorded; confirm whether a waiver "
            "was signed (45 C.F.R. § 149.420(c))."
        )

    elif template == NoticeTemplateCode.TEMPLATE_D:
        fa = claim.financial_assistance
        if not fa.nonprofit_hospital:
            blockers.append(
                "IRC § 501(r)(6) applies only to tax-exempt hospital organizations."
            )
        statement_date = claim.first_post_discharge_bill_date or claim.first_billing_date
        if statement_date is None:
            blockers.append(
                "Missing first post-discharge bill date; cannot verify the 120-day "
                "notice period."
            )
        elif (as_of - statement_date).days < 120 and fa.eca_start_date is not None:
            # ECA inside the moratorium is itself the violation; notice can go out.
            pass
        elif fa.fap_application_date is None:
            warnings.append(
                "FAP application status unrecorded; confirm whether an application "
                "window is open before sending."
            )

    return NoticeReadinessResult(
        ready=not blockers,
        template_code=template_code,
        blockers=tuple(blockers),
        warnings=tuple(warnings),
    )


@dataclass(frozen=True, slots=True)
class ClaimGroupSummary:
    """Aggregated view of claims sharing a collector track or facility NPI."""

    group_by: str
    group_key: str
    claim_ids: tuple[str, ...]
    claim_count: int
    total_billed: Decimal
    total_balance_due: Decimal
    critical_findings: int
    high_findings: int
    sol_expired_count: int
    duplicate_claim_ids: tuple[str, ...]
    multi_claim_cluster: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "group_by": self.group_by,
            "group_key": self.group_key,
            "claim_ids": list(self.claim_ids),
            "claim_count": self.claim_count,
            "total_billed": str(self.total_billed),
            "total_balance_due": str(self.total_balance_due),
            "critical_findings": self.critical_findings,
            "high_findings": self.high_findings,
            "sol_expired_count": self.sol_expired_count,
            "duplicate_claim_ids": list(self.duplicate_claim_ids),
            "multi_claim_cluster": self.multi_claim_cluster,
        }


def _decimal_or_zero(value: Any) -> Decimal:
    if value is None:
        return Decimal("0.00")
    try:
        return Decimal(str(value))
    except (ValueError, TypeError):
        return Decimal("0.00")


def _extract_group_token(claim: ClaimRecord, report: AuditReport, group_by: str) -> str:
    """Resolve a non-PII grouping token for the requested entity."""
    if group_by == "collector":
        # The intake schema carries no tokenized collector entity ID; the
        # collector track is the strongest non-PII grouping key available.
        candidates = (report.collector_track.value,)
    elif group_by == "facility":
        candidates = (claim.facility_npi, claim.provider_npi)
    else:
        raise ValueError(f"Unsupported group_by mode: {group_by}")
    for raw in candidates:
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
    return "UNSPECIFIED"


def _duplicate_signature(claim: ClaimRecord, report: AuditReport) -> tuple[str, ...]:
    """Non-PII signature for exact/near-duplicate claim detection."""
    rule_codes = tuple(sorted(item.rule_id for item in report.findings))
    return (
        claim.service_date.isoformat() if claim.service_date else "",
        _decimal_or_zero(claim.billing.total_charge).quantize(Decimal("0.01")),
        _decimal_or_zero(claim.billing.balance_billed).quantize(Decimal("0.01")),
        rule_codes,
    )


def group_claims_by_entity(
    items: Sequence[tuple[ClaimRecord, AuditReport, Sequence[AuditFinding]]],
    *,
    group_by: str = "collector",
) -> list[ClaimGroupSummary]:
    """Group filtered claims by track or facility, flagging duplicate signatures."""
    buckets: dict[str, list[tuple[ClaimRecord, AuditReport, Sequence[AuditFinding]]]] = {}
    for claim, report, matched in items:
        token = _extract_group_token(claim, report, group_by)
        buckets.setdefault(token, []).append((claim, report, matched))

    summaries: list[ClaimGroupSummary] = []
    for token, members in buckets.items():
        claim_ids: list[str] = []
        total_billed = Decimal("0.00")
        total_balance = Decimal("0.00")
        critical_count = 0
        high_count = 0
        sol_expired_count = 0
        seen_signatures: dict[tuple[str, ...], str] = {}
        duplicates: list[str] = []

        for claim, report, matched in members:
            cid = claim.claim_id
            claim_ids.append(cid)
            total_billed += _decimal_or_zero(claim.billing.total_charge)
            total_balance += _decimal_or_zero(claim.billing.balance_billed)
            for finding in (matched or report.findings):
                level = finding.severity.value.upper()
                if level == "CRITICAL":
                    critical_count += 1
                elif level == "HIGH":
                    high_count += 1
            if report.sol.expired:
                sol_expired_count += 1

            signature = _duplicate_signature(claim, report)
            if signature in seen_signatures:
                duplicates.append(cid)
            else:
                seen_signatures[signature] = cid

        summaries.append(
            ClaimGroupSummary(
                group_by=group_by,
                group_key=token,
                claim_ids=tuple(claim_ids),
                claim_count=len(members),
                total_billed=total_billed,
                total_balance_due=total_balance,
                critical_findings=critical_count,
                high_findings=high_count,
                sol_expired_count=sol_expired_count,
                duplicate_claim_ids=tuple(duplicates),
                multi_claim_cluster=len(members) > 1,
            )
        )

    summaries.sort(
        key=lambda group: (
            -group.critical_findings,
            -group.total_balance_due,
            -group.claim_count,
            group.group_key,
        )
    )
    return summaries


def render_group_summaries(
    summaries: Sequence[ClaimGroupSummary],
    *,
    fmt: str = "markdown",
) -> str:
    """Render grouped rollups as markdown or plain text without raw PII."""
    if not summaries:
        return "No claim groups to display."

    if fmt == "text":
        lines = ["GROUPED CLAIM SUMMARY"]
        for group in summaries:
            duplicates = (
                f" dups={','.join(group.duplicate_claim_ids)}"
                if group.duplicate_claim_ids
                else ""
            )
            lines.append(
                f"- [{group.group_by}={group.group_key}] claims={group.claim_count} "
                f"billed={_money(group.total_billed)} balance="
                f"{_money(group.total_balance_due)} crit={group.critical_findings} "
                f"high={group.high_findings}{duplicates}"
            )
        return "\n".join(lines)

    lines = [
        "## Grouped Claims by Tokenized Entity",
        "",
        "| Entity Token | Claims | Total Billed | Balance Due | Critical | High | Duplicates |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for group in summaries:
        duplicates = ", ".join(group.duplicate_claim_ids) or "none"
        lines.append(
            f"| `{group.group_key}` | {group.claim_count} | "
            f"{_money(group.total_billed)} | {_money(group.total_balance_due)} | "
            f"{group.critical_findings} | {group.high_findings} | {duplicates} |"
        )
    return "\n".join(lines)


_TRIAGE_RANK = _SEVERITY_RANK


def _triage_key(item: tuple[ClaimRecord, AuditReport]) -> tuple[int, date, str]:
    """Priority: highest severity first, then soonest response deadline."""
    claim, report = item
    return (
        -_TRIAGE_RANK.get(report.primary_finding.severity.value, 0),
        report.response_deadline,
        claim.claim_id,
    )


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------


def _heading(level: int, text: str, *, md: bool) -> str:
    # Keep statutory citations byte-for-byte exact in plain-text mode.
    return f"{'#' * level} {text}" if md else text


def _kv(key: str, value: str, *, md: bool) -> str:
    return f"- **{key}:** {value}" if md else f"{key}: {value}"


def _cell(value: str) -> str:
    """Make generated text safe inside a markdown table cell."""
    return value.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _statute_list(report: AuditReport) -> tuple[str, ...]:
    return tuple(
        sorted({item.statute for item in report.findings if item.statute != "N/A"})
    )


def _pseudonym(claim: ClaimRecord) -> str:
    """Derive the non-reversible registry pseudonym from a join token."""
    digest = claim.subject.join_key.rsplit(":", 1)[-1]
    return f"PSEUDO_{digest[:24]}"


def _money(value: Decimal) -> str:
    return f"{value:.2f}"


def _letter_context(claim: ClaimRecord, report: AuditReport) -> LetterContext:
    """Build a PII-free draft notice context from validated claim data."""
    allowed = (
        claim.billing.in_network_cost_sharing
        if claim.billing.in_network_cost_sharing is not None
        else claim.billing.allowed_amount
    )
    if allowed is None:
        allowed = Decimal("0.00")
    return LetterContext(
        case_id=claim.claim_id,
        recipient_name=claim.facility_name or claim.provider_name or "Unknown Facility",
        date_of_service=claim.service_date,
        billed_amount=claim.billing.total_charge,
        allowed_or_paid_amount=allowed,
        statute_citations=_statute_list(report),
        summary_notes=" ".join(item.summary for item in report.findings),
    )


def _render_notice(claim: ClaimRecord, report: AuditReport) -> str:
    """Render a template-specific draft dispute notice from non-PII fields."""
    ctx = _letter_context(claim, report)
    values = {
        "case_id": ctx.case_id,
        "facility": ctx.recipient_name,
        "service_date": ctx.date_of_service.isoformat(),
        "billed": f"${ctx.billed_amount:.2f}",
        "allowed": f"${ctx.allowed_or_paid_amount:.2f}",
        "deadline": report.response_deadline.isoformat(),
        "citations": ", ".join(ctx.statute_citations) or "Unspecified",
        "findings": ctx.summary_notes or "None provided.",
    }
    body = NOTICE_BODIES[report.recommended_template]
    lines = [
        f"Case Reference: {values['case_id']}",
        f"To: {values['facility']}",
        f"Date of Service: {values['service_date']}",
        f"Billed Amount: {values['billed']}",
        f"Allowed/Paid Amount: {values['allowed']}",
        f"Statutory Citations: {values['citations']}",
        f"Response Deadline: {values['deadline']}",
        f"Audit Findings: {values['findings']}",
        "",
        body,
        "",
        f"Note: {DISCLAIMER}",
    ]
    return "\n".join(lines) + "\n"


def render_report(
    claim: ClaimRecord,
    report: AuditReport,
    *,
    markdown: bool = True,
    include_notice: bool = True,
    include_guidance: bool = True,
    include_title: bool = True,
    as_of: date | None = None,
) -> str:
    """Render one claim's audit result as markdown or plain text.

    The input must already be a validated, tokenized :class:`ClaimRecord`; this
    function never accepts raw patient data and emits no direct identifiers.
    """
    md = markdown
    lines: list[str] = []
    if include_title:
        lines.extend(
            [
                _heading(1, "Keystone Health - Forensic Audit Summary", md=md),
                "",
                (f"> {DISCLAIMER}" if md else DISCLAIMER),
                "",
            ]
        )
    lines.extend(
        [
            _heading(2, f"Claim {claim.claim_id}", md=md),
            "",
            _kv("Audit date", report.audit_date.isoformat(), md=md),
            _kv("Service date", claim.service_date.isoformat(), md=md),
            _kv("Collector track", report.collector_track.value, md=md),
            _kv("Patient pseudonym", _pseudonym(claim), md=md),
            _kv(
                "Facility",
                claim.facility_name or claim.provider_name or "Unknown Facility",
                md=md,
            ),
            _kv("Total charge", f"${_money(claim.billing.total_charge)}", md=md),
        ]
    )
    allowed = (
        claim.billing.in_network_cost_sharing
        if claim.billing.in_network_cost_sharing is not None
        else claim.billing.allowed_amount
    )
    if allowed is not None:
        lines.append(_kv("Allowed / in-network cost-sharing", f"${_money(allowed)}", md=md))

    sol = report.sol
    lines.extend(
        [
            "",
            _heading(2, "Statute of limitations - 42 Pa.C.S. § 5525(a)", md=md),
            "",
            _kv("Accrual basis", sol.base_date.isoformat(), md=md),
            _kv("Effective start", sol.effective_start_date.isoformat(), md=md),
            _kv("Tolling days applied", str(sol.tolling_days_applied), md=md),
            _kv("Revived", "yes" if sol.revived else "no", md=md),
            _kv("SOL deadline", sol.sol_deadline.isoformat(), md=md),
            _kv(
                f"Expired as of {sol.as_of_date.isoformat()}",
                "yes" if sol.expired else "no",
                md=md,
            ),
        ]
    )

    lines.extend(
        ["", _heading(2, "Flagged statutory findings", md=md), ""]
    )
    if md:
        lines.extend(
            [
                "| Severity | Rule | Statute | Summary | Notice |",
                "|---|---|---|---|---|",
            ]
        )
        for item in report.findings:
            lines.append(
                "| {severity} | {rule} | {statute} | {summary} | {notice} |".format(
                    severity=_cell(item.severity.value),
                    rule=_cell(item.rule_id),
                    statute=_cell(item.statute),
                    summary=_cell(item.summary),
                    notice=_cell(item.template_code.value),
                )
            )
    else:
        for item in report.findings:
            lines.append(
                f"  - [{item.severity.value}] {item.rule_id} - {item.statute}: "
                f"{item.summary} (notice {item.template_code.value})"
            )

    if include_guidance:
        lines.extend(
            [
                "",
                _heading(2, "Plain-language guidance", md=md),
                "",
            ]
        )
        for item in report.findings:
            meaning, next_step = RULE_GUIDANCE.get(item.rule_id, _GENERIC_GUIDANCE)
            lines.extend(
                [
                    _heading(
                        3, f"{item.severity.value} - {item.rule_id}", md=md
                    ),
                    _kv("What this means", meaning, md=md),
                    _kv("What to do next", next_step, md=md),
                    "",
                ]
            )

    template = report.recommended_template
    detail = TEMPLATE_DETAILS[template]
    citations = _statute_list(report)
    lines.extend(
        [
            "",
            _heading(2, "Recommended dispute notice", md=md),
            "",
            _kv(
                "Template",
                (f"`{template.value}`" if md else template.value) + f" - {detail.title}",
                md=md,
            ),
            _kv(
                "Statutory citations",
                ", ".join(citations) if citations else "N/A",
                md=md,
            ),
            _kv("Response deadline", report.response_deadline.isoformat(), md=md),
            _kv(
                "Days allowed",
                str(STATUTORY_DEADLINE_DAYS[template]),
                md=md,
            ),
            _kv("Recommended action", detail.action, md=md),
        ]
    )

    if include_notice:
        readiness = evaluate_notice_readiness(
            claim, report, as_of=as_of or report.audit_date
        )
        badge = "READY TO SEND" if readiness.ready else "BLOCKED - PREREQUISITES MISSING"
        lines.extend(
            [
                "",
                _heading(
                    3,
                    f"Notice readiness - {readiness.template_code} - {badge}",
                    md=md,
                ),
                "",
            ]
        )
        if md:
            lines.append(
                "- **Blocking prerequisites:** "
                + ("; ".join(readiness.blockers) or "none")
            )
            lines.append(
                "- **Evidentiary advisories:** "
                + ("; ".join(readiness.warnings) or "none")
            )
        else:
            lines.append(
                f"  [{'READY' if readiness.ready else 'BLOCKED'}] prerequisites: "
                + ("; ".join(readiness.blockers) or "none")
            )
            lines.append(
                "  [WARNING] advisories: "
                + ("; ".join(readiness.warnings) or "none")
            )
        lines.append("")

        letter = _render_notice(claim, report)
        lines.extend(
            [
                "",
                _heading(
                    3,
                    "Draft notice (non-PII fields; verify recipient before sending)",
                    md=md,
                ),
                "",
            ]
        )
        if md:
            lines.extend(["```text", letter.rstrip("\n"), "```"])
        else:
            lines.extend(["----", letter.rstrip("\n"), "----"])

    return "\n".join(lines) + "\n"


def _anchor(claim_id: str) -> str:
    """Markdown anchor matching the ``## Claim <id>`` heading."""
    normalized = "".join(
        "-" if char in " .:_-" else char for char in claim_id.casefold()
    )
    while "--" in normalized:
        normalized = normalized.replace("--", "-")
    return f"#claim-{normalized}"


def _window(report: AuditReport, as_of: date) -> str:
    """Human-readable response window relative to the audit date."""
    deadline = report.response_deadline.isoformat()
    days = (report.response_deadline - as_of).days
    if days < 0:
        return f"{deadline} (overdue {-days}d)"
    if days == 0:
        return f"{deadline} (due today)"
    return f"{deadline} ({days}d left)"


def render_triage_summary(
    items: Sequence[tuple[ClaimRecord, AuditReport]],
    *,
    as_of: date,
    markdown: bool = True,
) -> str:
    """Render a batch-level dashboard: counts, severity queue, and quick links."""
    md = markdown
    counts = {level: 0 for level in _TRIAGE_RANK}
    time_barred = 0
    ranked: list[tuple[ClaimRecord, AuditReport]] = []

    for claim, report in items:
        for finding in report.findings:
            level = finding.severity.value
            counts[level] = counts.get(level, 0) + 1
        if report.sol.expired:
            time_barred += 1
        ranked.append((claim, report))

    ranked.sort(key=_triage_key)

    severity_line = ", ".join(f"{level}: {counts[level]}" for level in _TRIAGE_RANK)
    lines: list[str] = [
        _heading(1, "Keystone Health - Triage Summary", md=md),
        "",
        (f"> {DISCLAIMER}" if md else DISCLAIMER),
        "",
        _kv("As of", as_of.isoformat(), md=md),
        _kv("Claims reviewed", str(len(items)), md=md),
        _kv("Findings by severity", severity_line, md=md),
        _kv("Time-barred claims", str(time_barred), md=md),
        "",
        _heading(2, "Review queue (highest severity first)", md=md),
        "",
    ]

    if md:
        lines.extend(
            [
                "| Priority | Claim | Track | Lead finding | Notice | Response window |",
                "|---|---|---|---|---|---|",
            ]
        )
        for priority, (claim, report) in enumerate(ranked, start=1):
            primary = report.primary_finding
            label = f"[{claim.claim_id}]({_anchor(claim.claim_id)})"
            lines.append(
                f"| {priority} | {label} | {report.collector_track.value} | "
                f"{primary.severity.value} {_cell(primary.rule_id)} | "
                f"{report.recommended_template.value} | "
                f"{_cell(_window(report, as_of))} |"
            )
    else:
        for priority, (claim, report) in enumerate(ranked, start=1):
            primary = report.primary_finding
            lines.append(
                f"  {priority}. {claim.claim_id} - "
                f"[{primary.severity.value}] {primary.rule_id} - "
                f"{report.recommended_template.value} - {_window(report, as_of)}"
            )

    return "\n".join(lines) + "\n"


def render_triage_csv(
    items: Sequence[tuple[ClaimRecord, AuditReport]],
    *,
    as_of: date,
    group_by: str = "collector",
) -> str:
    """Render the batch triage queue as deterministic, PII-free CSV."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [
            "priority",
            "claim_id",
            "audit_date",
            "service_date",
            "collector_track",
            "lead_severity",
            "lead_rule",
            "notice_template",
            "response_deadline",
            "days_remaining",
            "time_barred",
            "total_charge",
            "allowed_amount",
            "primary_statute",
            "facility",
            "group_token",
            "is_duplicate_candidate",
            "notice_ready",
            "notice_blocker_count",
            "note",
        ]
    )
    seen_signatures: dict[tuple[str, ...], str] = {}
    for priority, (claim, report) in enumerate(sorted(items, key=_triage_key), start=1):
        primary = report.primary_finding
        allowed = (
            claim.billing.in_network_cost_sharing
            if claim.billing.in_network_cost_sharing is not None
            else claim.billing.allowed_amount
        )
        if allowed is None:
            allowed = Decimal("0.00")
        signature = _duplicate_signature(claim, report)
        is_duplicate = signature in seen_signatures
        seen_signatures.setdefault(signature, claim.claim_id)
        readiness = evaluate_notice_readiness(claim, report, as_of=as_of)
        writer.writerow(
            [
                priority,
                claim.claim_id,
                report.audit_date.isoformat(),
                claim.service_date.isoformat(),
                report.collector_track.value,
                primary.severity.value,
                primary.rule_id,
                report.recommended_template.value,
                report.response_deadline.isoformat(),
                (report.response_deadline - as_of).days,
                "yes" if report.sol.expired else "no",
                _money(claim.billing.total_charge),
                _money(allowed),
                primary.statute,
                claim.facility_name or claim.provider_name or "Unknown Facility",
                _extract_group_token(claim, report, group_by),
                "yes" if is_duplicate else "no",
                "yes" if readiness.ready else "no",
                len(readiness.blockers),
                DISCLAIMER,
            ]
        )
    return output.getvalue()


# ---------------------------------------------------------------------------
# Filtering and structured export
# ---------------------------------------------------------------------------


def filter_report_findings(
    report: AuditReport,
    *,
    min_severity: str | None = None,
    rules: Sequence[str] | None = None,
) -> list[AuditFinding]:
    """Return findings at/above a severity threshold and matching any rule ID.

    Matching is case-insensitive and whitespace-tolerant.  An empty ``rules``
    sequence means "no rule filter"; a severity threshold of ``None`` disables
    severity filtering.
    """
    min_rank = _SEVERITY_RANK[min_severity.strip().upper()] if min_severity else 0
    allowed_rules = {
        rule.strip().upper() for rule in (rules or ()) if rule and rule.strip()
    }

    matched: list[AuditFinding] = []
    for finding in report.findings:
        if _SEVERITY_RANK.get(finding.severity.value.upper(), 0) < min_rank:
            continue
        if allowed_rules and finding.rule_id.strip().upper() not in allowed_rules:
            continue
        matched.append(finding)
    return matched


def _serialize_claim_record(
    claim: ClaimRecord,
    report: AuditReport,
    matched_findings: Sequence[AuditFinding],
    *,
    as_of: date,
    include_notice: bool = True,
    include_guidance: bool = True,
) -> dict[str, Any]:
    """Build one PII-free structured triage record."""
    lead = matched_findings[0] if matched_findings else report.primary_finding
    serialized_findings: list[dict[str, Any]] = []
    for item in matched_findings:
        entry: dict[str, Any] = {
            "rule_id": item.rule_id,
            "severity": item.severity.value,
            "statute": item.statute,
            "summary": item.summary,
            "template_code": item.template_code.value,
        }
        if include_guidance:
            meaning, next_step = RULE_GUIDANCE.get(
                item.rule_id.strip().upper(), _GENERIC_GUIDANCE
            )
            entry["guidance"] = {
                "what_this_means": meaning,
                "next_step": next_step,
            }
        serialized_findings.append(entry)

    payload: dict[str, Any] = {
        "claim_id": claim.claim_id,
        "track": report.collector_track.value,
        "as_of": as_of.isoformat(),
        "response_deadline": report.response_deadline.isoformat(),
        "sol_expired": bool(report.sol.expired),
        "primary_finding": {
            "rule_id": lead.rule_id,
            "severity": lead.severity.value,
            "template_code": lead.template_code.value,
        },
        "findings": serialized_findings,
    }

    if include_notice:
        template = report.recommended_template
        detail = TEMPLATE_DETAILS.get(template)
        readiness = evaluate_notice_readiness(claim, report, as_of=as_of)
        payload["recommended_notice"] = {
            "template_code": readiness.template_code,
            "title": detail.title if detail else readiness.template_code,
            "action": detail.action if detail else "",
            "response_deadline": report.response_deadline.isoformat(),
            "readiness": readiness.to_dict(),
        }
    return payload


def render_json(
    items: Sequence[tuple[ClaimRecord, AuditReport, Sequence[AuditFinding]]],
    *,
    as_of: date,
    include_notice: bool = True,
    include_guidance: bool = True,
    groups: Sequence[ClaimGroupSummary] | None = None,
) -> str:
    """Render a single JSON envelope with severity counts and claim records."""
    severity_counts = {level.value: 0 for level in FindingSeverityLevel}
    time_barred = 0
    records: list[dict[str, Any]] = []

    for claim, report, matched in items:
        if report.sol.expired:
            time_barred += 1
        for finding in matched:
            level = finding.severity.value.upper()
            if level in severity_counts:
                severity_counts[level] += 1
        records.append(
            _serialize_claim_record(
                claim,
                report,
                matched,
                as_of=as_of,
                include_notice=include_notice,
                include_guidance=include_guidance,
            )
        )

    envelope = {
        "as_of": as_of.isoformat(),
        "claims_reviewed": len(items),
        "severity_counts": severity_counts,
        "time_barred_claims": time_barred,
        "claims": records,
        "groups": [group.to_dict() for group in (groups or ())],
    }
    return json.dumps(envelope, indent=2, ensure_ascii=False)


def render_jsonl(
    items: Sequence[tuple[ClaimRecord, AuditReport, Sequence[AuditFinding]]],
    *,
    as_of: date,
    include_notice: bool = True,
    include_guidance: bool = True,
) -> str:
    """Render one compact JSON object per claim, newline-delimited."""
    lines = [
        json.dumps(
            _serialize_claim_record(
                claim,
                report,
                matched,
                as_of=as_of,
                include_notice=include_notice,
                include_guidance=include_guidance,
            ),
            separators=(",", ":"),
            ensure_ascii=False,
        )
        for claim, report, matched in items
    ]
    return "\n".join(lines) + ("\n" if lines else "")


# ---------------------------------------------------------------------------
# Intake / IO
# ---------------------------------------------------------------------------


def _sanitizer_from_args(args: argparse.Namespace) -> PiiSanitizer | None:
    key = os.environ.get(args.key_env)
    salt = os.environ.get(args.salt_env)
    if not key and not salt:
        return None
    return PiiSanitizer(key or "", salt or "")


def _load_json(path: Path) -> Any:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        raise ClaimSchemaError("$", "could not read the input file") from None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raise ClaimSchemaError("$", "input is not valid JSON") from None


def resolve_input_paths(
    inputs: Sequence[str | Path],
    *,
    follow_symlinks: bool = False,
) -> list[Path]:
    """Resolve files/directories into a sorted, deduplicated list of JSON paths.

    Directories are walked recursively; dotfiles, non-JSON files, and symlinked
    files/directories are skipped unless ``follow_symlinks`` is set.  Explicit
    symlink inputs are refused by default so an operator cannot be tricked into
    reading outside the intended intake directory.
    """
    discovered: dict[str, Path] = {}

    for raw in inputs:
        candidate = Path(raw)
        if not follow_symlinks and candidate.is_symlink():
            raise ValueError("refusing symlink input path")
        if not candidate.exists():
            raise FileNotFoundError("input path does not exist")
        if candidate.is_dir():
            for root, dirs, files in os.walk(candidate, followlinks=follow_symlinks):
                root_path = Path(root)
                if follow_symlinks:
                    dirs.sort()
                else:
                    dirs[:] = sorted(
                        name for name in dirs if not (root_path / name).is_symlink()
                    )
                for name in sorted(files):
                    if name.startswith(".") or not name.lower().endswith(".json"):
                        continue
                    file_path = root_path / name
                    if not follow_symlinks and file_path.is_symlink():
                        continue
                    discovered[str(file_path.resolve())] = file_path
        elif candidate.is_file():
            discovered[str(candidate.resolve())] = candidate
        else:
            raise ValueError("unsupported input path type")

    return [discovered[key] for key in sorted(discovered)]


def _check_overwrite_target(
    target_path: str | Path | None,
    *,
    force: bool = False,
    label: str = "output",
) -> str | None:
    """Return an error message when an existing target would be overwritten."""
    if not target_path or force:
        return None
    path = Path(target_path)
    if path.exists():
        return (
            f"Refusing to overwrite existing {label} file '{path}'. "
            "Pass --force to overwrite."
        )
    return None


def _atomic_write_text(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` atomically with POSIX 0600 permissions."""
    if path.is_symlink():
        raise ReportCliError("output path must not be a symlink")
    parent = path.parent
    os.makedirs(parent, mode=0o700, exist_ok=True)
    previous_umask = os.umask(0o077)
    try:
        fd, tmp_name = tempfile.mkstemp(prefix=".audit-report-", dir=str(parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
    finally:
        os.umask(previous_umask)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.audit_report_cli",
        description="Render a human-readable forensic audit summary per claim.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  KEYSTONE_PII_HMAC_KEY=... KEYSTONE_PII_HMAC_SALT=... \\\n"
            "    python3 -m src.audit_report_cli -i fixtures/claims/*.json -o report.md\n"
            "  python3 -m src.audit_report_cli -i tokenized.json --format text --no-notice\n"
            "  python3 -m src.audit_report_cli -i *.json --summary-only --fail-on-critical\n"
            "  python3 -m src.audit_report_cli -i claims/ --export-csv triage.csv\n"
            "  python3 -m src.audit_report_cli -i claims/ --check-only \\\n"
            "    --fail-on-critical --strict-notice-readiness\n"
            "\n"
            "exit codes:\n"
            "  0  success (all enabled gates passed)\n"
            "  2  input, configuration, or output error\n"
            "  3  critical finding present with --fail-on-critical\n"
            "  4  blocking notice prerequisites with --strict-notice-readiness\n"
            "  5  existing output target and --force was not passed\n"
        ),
    )
    parser.add_argument(
        "--input",
        "-i",
        type=Path,
        nargs="+",
        required=True,
        help="Claim JSON files or directories (scanned recursively for .json files).",
    )
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=None,
        help="Override the audit evaluation date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--format",
        choices=[item.value for item in ReportFormat],
        default=ReportFormat.MARKDOWN.value,
        help="Output format: markdown, text, json, or jsonl (default: markdown).",
    )
    parser.add_argument(
        "--min-severity",
        choices=[level.value for level in FindingSeverityLevel],
        default=None,
        help="Keep only findings at or above this severity level.",
    )
    parser.add_argument(
        "--rule",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Keep only findings matching RULE_ID (repeatable, case-insensitive).",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        help="Write the report atomically here (mode 0600) instead of stdout.",
    )
    parser.add_argument(
        "--export-csv",
        type=Path,
        help="Also write a PII-free triage queue as CSV here (mode 0600).",
    )
    parser.add_argument(
        "--export-packet-dir",
        type=Path,
        help="Also write per-claim dispute packet directories here (delegates to src.dispute_packet_export).",
    )
    parser.add_argument(
        "--no-notice",
        action="store_true",
        help="Omit the fill-in draft dispute notice section.",
    )
    parser.add_argument(
        "--no-guidance",
        action="store_true",
        help="Omit the plain-language 'what this means / what to do next' section.",
    )
    parser.add_argument(
        "--no-summary",
        action="store_true",
        help="Omit the batch triage summary at the top of the report.",
    )
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="Emit only the triage dashboard, without per-claim detail.",
    )
    parser.add_argument(
        "--group-by",
        choices=("none", "collector", "facility"),
        default="collector",
        help="Group filtered claims by collector track or facility NPI.",
    )
    parser.add_argument(
        "--strict-notice-readiness",
        action="store_true",
        help="Exit 4 if any included claim has blocking notice prerequisites.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Run checks and gates without writing report, JSON/JSONL, or CSV bodies.",
    )
    parser.add_argument(
        "--force",
        "--overwrite",
        action="store_true",
        help="Allow overwriting existing -o/--output, --export-csv, or --export-packet-dir targets.",
    )
    parser.add_argument(
        "--fail-on-critical",
        action="store_true",
        help="Exit 3 if any CRITICAL finding is present (for CI gating).",
    )
    parser.add_argument("--key-env", default="KEYSTONE_PII_HMAC_KEY")
    parser.add_argument("--salt-env", default="KEYSTONE_PII_HMAC_SALT")
    return parser


def _run_compact(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="audit_report_cli.py compact", description="Deduplicate a JSONL ledger by (record_key, record_hash).")
    parser.add_argument("command", choices=["compact"])
    parser.add_argument("--input", required=True, type=Path, help="Path to raw/compacted JSONL ledger file.")
    parser.add_argument("--output", required=True, type=Path, help="Path to output compacted JSONL ledger file (0600).")
    args = parser.parse_args(argv)
    try:
        summary = compact_jsonl_ledger(args.input, args.output)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        sys.stderr.write(f"ERROR Compact failed: {exc}\n")
        return EXIT_ERROR
    sys.stdout.write(json.dumps(summary, sort_keys=True, separators=(",", ":")) + "\n")
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    raw_argv = list(argv) if argv is not None else sys.argv[1:]
    if raw_argv and raw_argv[0] == "compact":
        return _run_compact(raw_argv)
    parser = _build_parser()
    args = parser.parse_args(raw_argv)
    as_of = args.as_of or date.today()
    markdown = args.format == ReportFormat.MARKDOWN.value

    if not args.check_only:
        for target, label in (
            (args.output, "report output"),
            (args.export_csv, "CSV export"),
            (args.export_packet_dir, "dispute packet export directory"),
        ):
            problem = _check_overwrite_target(target, force=args.force, label=label)
            if problem:
                sys.stderr.write(problem + "\n")
                return EXIT_OVERWRITE_BLOCKED

    try:
        sanitizer = _sanitizer_from_args(args)
        engine = OrEngine()
        items: list[tuple[ClaimRecord, AuditReport]] = []
        for path in resolve_input_paths(args.input):
            claim = ClaimRecord.from_dict(_load_json(path), sanitizer)
            items.append((claim, engine.audit_claim(claim, as_of_date=as_of)))
    except SanitizerConfigError as exc:
        # Error messages name configuration, never the patient data in the file.
        sys.stderr.write(f"error: {exc}\n")
        sys.stderr.write(
            f"hint: set {args.key_env} and {args.salt_env} for raw claims, "
            "or supply already-tokenized input.\n"
        )
        return 2
    except (
        ClaimSchemaError,
        ReportCliError,
        AdvocacyLetterError,
        FileNotFoundError,
        ValueError,
    ) as exc:
        # Validation messages name fields and expectations, never values.
        sys.stderr.write(f"error: {exc}\n")
        if isinstance(exc, ClaimSchemaError):
            sys.stderr.write(
                "hint: check field names and value formats, or run "
                "'python3 -m src.schema validate --input <file>' first.\n"
            )
        return 2

    # Keep ordering deterministic and aligned with the triage queue.
    items.sort(key=_triage_key)

    filtering_active = bool(args.min_severity or args.rule)
    filtered_items: list[tuple[ClaimRecord, AuditReport, list[AuditFinding]]] = []
    for claim, report in items:
        matched = filter_report_findings(
            report, min_severity=args.min_severity, rules=args.rule
        )
        if filtering_active and not matched:
            continue
        filtered_items.append((claim, report, matched))

    critical_count = sum(
        1
        for _, _, matched in filtered_items
        for finding in matched
        if finding.severity.value == "CRITICAL"
    )
    blocked_notices = sum(
        1
        for claim, report, _ in filtered_items
        if not evaluate_notice_readiness(claim, report, as_of=as_of).ready
    )
    group_summaries = (
        group_claims_by_entity(filtered_items, group_by=args.group_by)
        if args.group_by != "none"
        else []
    )

    if args.check_only:
        sys.stderr.write(
            f"Check complete for {len(filtered_items)} claim(s) "
            f"({critical_count} critical finding(s), "
            f"{blocked_notices} notice blocker(s)).\n"
        )
        if args.fail_on_critical and critical_count > 0:
            return EXIT_CRITICAL
        if args.strict_notice_readiness and blocked_notices > 0:
            return EXIT_NOTICE_BLOCKED
        return EXIT_OK

    future_service_dates = sum(
        1 for claim, _, _ in filtered_items if claim.service_date > as_of
    )
    if future_service_dates:
        sys.stderr.write(
            f"warning: as-of date precedes {future_service_dates} service date(s); "
            "verify the evaluation date.\n"
        )

    if args.format == ReportFormat.JSON.value:
        output = (
            render_json(
                filtered_items,
                as_of=as_of,
                include_notice=not args.no_notice,
                include_guidance=not args.no_guidance,
                groups=group_summaries,
            )
            + "\n"
        )
    elif args.format == ReportFormat.JSONL.value:
        output = render_jsonl(
            filtered_items,
            as_of=as_of,
            include_notice=not args.no_notice,
            include_guidance=not args.no_guidance,
        )
    else:
        sections: list[str] = []
        if not args.no_summary:
            sections.append(
                render_triage_summary(
                    [(claim, report) for claim, report, _ in filtered_items],
                    as_of=as_of,
                    markdown=markdown,
                )
            )
        if not args.summary_only:
            for claim, report, _ in filtered_items:
                sections.append(
                    render_report(
                        claim,
                        report,
                        markdown=markdown,
                        include_notice=not args.no_notice,
                        include_guidance=not args.no_guidance,
                        include_title=args.no_summary and len(filtered_items) == 1,
                        as_of=as_of,
                    )
                )
        if group_summaries:
            sections.append(
                render_group_summaries(
                    group_summaries,
                    fmt=args.format if markdown else "text",
                )
            )
        output = "\n\n---\n\n".join(sections) + "\n"

    if args.output is not None:
        try:
            _atomic_write_text(args.output, output)
        except (OSError, ReportCliError) as exc:
            sys.stderr.write(f"error: could not write report ({exc})\n")
            return 2
        critical = critical_count
        detail = {
            ReportFormat.JSON.value: "JSON payload",
            ReportFormat.JSONL.value: "JSONL records",
        }.get(args.format, "triage summary" if args.summary_only else "claim report(s)")
        sys.stderr.write(
            f"Wrote {detail} for {len(filtered_items)} claim(s) to {args.output} "
            f"({critical} critical finding(s)).\n"
        )
    else:
        sys.stdout.write(output)

    if args.export_csv is not None:
        try:
            _atomic_write_text(
                args.export_csv,
                render_triage_csv(
                    [(claim, report) for claim, report, _ in filtered_items],
                    as_of=as_of,
                    group_by=args.group_by,
                ),
            )
        except (OSError, ReportCliError) as exc:
            sys.stderr.write(f"error: could not write triage CSV ({exc})\n")
            return 2
        sys.stderr.write(
            f"Wrote triage CSV for {len(filtered_items)} claim(s) to {args.export_csv}.\n"
        )

    if args.fail_on_critical and critical_count > 0:
        return EXIT_CRITICAL
    if args.strict_notice_readiness and blocked_notices > 0:
        return EXIT_NOTICE_BLOCKED

    if args.export_packet_dir is not None and not args.check_only:
        try:
            from src.dispute_packet_export import (
                audit_finding_to_packet_dict,
                build_claim_packet,
                write_dispute_packet,
            )

            written = 0
            for claim, report, matched in filtered_items:
                claim_obj = {
                    "claim_id": getattr(claim, "claim_id", ""),
                    "status": getattr(report, "status", None).value if getattr(report, "status", None) is not None else "UNKNOWN",
                    "collector_track": getattr(getattr(claim, "collector_type", None), "value", None),
                    "findings": [audit_finding_to_packet_dict(f) for f in matched],
                }
                packet = build_claim_packet(claim_obj, as_of=as_of.isoformat())
                write_dispute_packet(packet, args.export_packet_dir, force=args.force)
                written += 1
            sys.stderr.write(
                f"Wrote {written} dispute packet(s) to {args.export_packet_dir}.\n"
            )
        except Exception as exc:
            sys.stderr.write(f"error: could not write dispute packet(s) ({exc})\n")
            return EXIT_EXPORT_FAILED

    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
