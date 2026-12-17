"""Statutory audit rules engine for medical-debt claim review.

Design principles
-----------------
- **Pure functions.** Every rule takes an already-sanitized ``ClaimRecord``
  plus an :class:`AuditConfig` and returns :class:`Finding` objects. No I/O,
  no wall clock, no network.
- **Deterministic.** The evaluation date is an input (``AuditConfig.as_of``),
  so the same record and config always produce the same report.
- **No PII.** ``ClaimRecord`` only contains ``PiiRef`` tokens, and findings
  carry non-PII facts (dates, amounts, codes, record IDs).
- **Honest about limits.** When a rule cannot be evaluated for lack of facts
  it emits a data-gap finding naming exactly what is missing. Findings are
  facially indications for review, never legal conclusions.

Nothing in this module is legal advice. Citations are included so counsel can
verify each rule against current law before it is relied on.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any

from schema import (
    ClaimRecord,
    DebtSnapshot,
    FacilityType,
    NetworkStatus,
    SourceType,
)

# ---------------------------------------------------------------------------
# Core value objects
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Citation:
    """A legal authority and the topic it supports."""

    authority: str
    topic: str


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


SEVERITY_ORDER = (Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO)


@dataclass(frozen=True, slots=True)
class Finding:
    """One audit observation. ``facts`` must never contain raw PII."""

    code: str
    rule: str
    severity: Severity
    summary: str
    citation: Citation | None = None
    facts: Mapping[str, str] = field(default_factory=dict)
    action: str | None = None
    gaps: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "rule": self.rule,
            "severity": self.severity.value,
            "summary": self.summary,
            "citation": (
                None
                if self.citation is None
                else {
                    "authority": self.citation.authority,
                    "topic": self.citation.topic,
                }
            ),
            "facts": dict(self.facts),
            "action": self.action,
            "gaps": list(self.gaps),
        }


class SolAccrualBasis(str, Enum):
    """Which document date starts the limitations period."""

    DATE_OF_SERVICE = "date_of_service"
    FIRST_DELINQUENCY = "first_delinquency"
    STATEMENT_DATE = "statement_date"


def _as_decimal(value: Any) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


@dataclass(frozen=True, slots=True)
class AuditConfig:
    """Legal parameters for an audit run.

    Defaults reflect the working assumptions of this project; they are not
    legal determinations. ``as_of`` is required so reports stay reproducible.
    """

    as_of: dt.date
    sol_years: int = 4
    sol_accrual_basis: SolAccrualBasis = SolAccrualBasis.DATE_OF_SERVICE
    sol_restart_on_payment: bool = True
    validation_notice_days: int = 5
    nsa_cost_share_ceiling: Decimal | None = None
    eca_notice_days: int = 120
    eca_wait_days: int = 240
    mpfs_review_multiple: Decimal = Decimal("2.0")

    def __post_init__(self) -> None:
        if isinstance(self.as_of, dt.datetime) or not isinstance(self.as_of, dt.date):
            raise ValueError("as_of must be a date")
        for name in (
            "sol_years",
            "validation_notice_days",
            "eca_notice_days",
            "eca_wait_days",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.nsa_cost_share_ceiling is not None:
            ceiling = _as_decimal(self.nsa_cost_share_ceiling)
            if not Decimal("0") < ceiling <= Decimal("1"):
                raise ValueError("nsa_cost_share_ceiling must be in (0, 1]")
        if _as_decimal(self.mpfs_review_multiple) < Decimal("1"):
            raise ValueError("mpfs_review_multiple must be >= 1")


@dataclass(frozen=True, slots=True)
class FeeSchedule:
    """Per-unit benchmark rates in cents, keyed by service code."""

    rates_cents: Mapping[str, int]
    label: str = "MPFS benchmark"

    def rate_for(self, cpt: str) -> int | None:
        return self.rates_cents.get(cpt.strip().upper())

    @classmethod
    def from_mapping(
        cls, rates: Mapping[str, int], *, label: str = "MPFS benchmark"
    ) -> FeeSchedule:
        cleaned: dict[str, int] = {}
        for cpt, cents in rates.items():
            if isinstance(cents, bool) or not isinstance(cents, int) or cents <= 0:
                raise ValueError(f"invalid benchmark for CPT {cpt!r}: {cents!r}")
            cleaned[str(cpt).strip().upper()] = cents
        if not cleaned:
            raise ValueError("fee schedule must contain at least one rate")
        return cls(cleaned, label)


@dataclass(frozen=True, slots=True)
class AuditReport:
    record_id: str
    as_of: dt.date
    findings: tuple[Finding, ...]

    def counts(self) -> dict[str, int]:
        result = {severity.value: 0 for severity in Severity}
        for finding in self.findings:
            result[finding.severity.value] += 1
        return result

    def to_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "as_of": self.as_of.isoformat(),
            "counts": self.counts(),
            "findings": [finding.to_dict() for finding in self.findings],
        }

    def to_markdown(self) -> str:
        counts = self.counts()
        lines = [
            f"# Forensic audit summary -- {self.record_id}",
            "",
            f"**Evaluation date:** {self.as_of.isoformat()}",
            "",
            "**Findings:** "
            + ", ".join(
                f"{counts[severity.value]} {severity.value}"
                for severity in SEVERITY_ORDER
                if counts[severity.value]
            ),
            "",
            "_Engineering heuristics for review, not legal advice._",
            "",
            "| Severity | Code | Summary |",
            "| --- | --- | --- |",
        ]
        for finding in self.findings:
            lines.append(
                f"| {finding.severity.value.upper()} | {finding.code} | {finding.summary} |"
            )
        lines.extend(["", "## Details"])
        for finding in self.findings:
            lines.extend(
                [
                    "",
                    f"### {finding.severity.value.upper()} -- {finding.code}",
                    "",
                    finding.summary,
                ]
            )
            if finding.citation is not None:
                lines.extend(
                    [
                        "",
                        f"- **Citation:** {finding.citation.authority} -- {finding.citation.topic}",
                    ]
                )
            for key, value in finding.facts.items():
                lines.append(f"- **{key}:** {value}")
            if finding.action:
                lines.append(f"- **Recommended next step:** {finding.action}")
            if finding.gaps:
                lines.append(f"- **Data still needed:** {'; '.join(finding.gaps)}")
        return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Date math
# ---------------------------------------------------------------------------


def add_years(value: dt.date, years: int) -> dt.date:
    """Add calendar years, clamping Feb 29 to Feb 28 in non-leap years."""
    if years < 0:
        raise ValueError("years must be >= 0")
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(year=value.year + years, day=28)


# ---------------------------------------------------------------------------
# Citations
# ---------------------------------------------------------------------------

_CITATION_PA_SOL = Citation(
    "42 Pa.C.S. § 5525",
    "Pennsylvania contract limitations period (4 years; accrual and tolling must be confirmed)",
)
_CITATION_FDCPA = Citation(
    "15 U.S.C. § 1692g",
    "FDCPA validation notice; FCEUA adopts the same standard",
)
_CITATION_NSA = Citation(
    "45 U.S.C. § 300gg-131; 45 C.F.R. § 149.110",
    "No Surprises Act protections for emergency and certain out-of-network services",
)
_CITATION_501R = Citation(
    "26 U.S.C. § 501(r)(6); 26 C.F.R. § 1.501(r)-6",
    "nonprofit hospital extraordinary collection action limits and financial assistance",
)
_CITATION_MPFS = Citation(
    "Social Security Act § 1848; 42 C.F.R. Part 414",
    "Medicare Physician Fee Schedule (pricing benchmark only, not a legal cap)",
)


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------


def _accrual_date(
    debt: DebtSnapshot, basis: SolAccrualBasis
) -> dt.date | None:
    if basis is SolAccrualBasis.DATE_OF_SERVICE:
        return debt.date_of_service
    if basis is SolAccrualBasis.FIRST_DELINQUENCY:
        return debt.date_first_delinquency
    if basis is SolAccrualBasis.STATEMENT_DATE:
        return debt.statement_date
    raise ValueError(f"unsupported accrual basis: {basis}")


def rule_statute_of_limitations(
    record: ClaimRecord, config: AuditConfig
) -> list[Finding]:
    """PA 4-year contract limitations check with optional payment restart."""
    if record.debt is None:
        return [
            Finding(
                code="SOL-DATA",
                rule="PA-SOL",
                severity=Severity.INFO,
                summary="No debt dates available; limitations exposure could not be evaluated.",
                citation=_CITATION_PA_SOL,
                gaps=("debt section with service, statement or delinquency dates",),
            )
        ]
    debt = record.debt
    basis = config.sol_accrual_basis
    original = _accrual_date(debt, basis)
    if original is None:
        return [
            Finding(
                code="SOL-DATA",
                rule="PA-SOL",
                severity=Severity.INFO,
                summary="The date needed to start the limitations period is missing.",
                citation=_CITATION_PA_SOL,
                facts={"accrual_basis": basis.value},
                gaps=(f"{basis.value} date",),
            )
        ]

    accrual = original
    restarted: dt.date | None = None
    if (
        config.sol_restart_on_payment
        and debt.last_payment_date is not None
        and debt.last_payment_date > original
    ):
        restarted = debt.last_payment_date
        accrual = restarted

    expiration = add_years(accrual, config.sol_years)
    days = (expiration - config.as_of).days
    facts = {
        "accrual_basis": basis.value,
        "original_accrual_date": original.isoformat(),
        "expiration_date": expiration.isoformat(),
    }
    if restarted is not None:
        facts["restarted_by_payment"] = restarted.isoformat()

    if config.as_of >= expiration:
        facts["days_past_expiration"] = str(-days)
        return [
            Finding(
                code="SOL-EXPIRED",
                rule="PA-SOL",
                severity=Severity.HIGH,
                summary=(
                    f"Claim is facially time-barred: the {config.sol_years}-year period "
                    f"appears to have expired on {expiration.isoformat()}."
                ),
                citation=_CITATION_PA_SOL,
                facts=facts,
                action=(
                    "Verify accrual, tolling and any written acknowledgment, then raise "
                    "the statute of limitations as an affirmative defense."
                ),
            )
        ]

    facts["days_remaining"] = str(days)
    return [
        Finding(
            code="SOL-ACTIVE",
            rule="PA-SOL",
            severity=Severity.INFO,
            summary=(
                f"Claim appears within the {config.sol_years}-year period; "
                f"{days} day(s) remain before the facial expiration date."
            ),
            citation=_CITATION_PA_SOL,
            facts=facts,
        )
    ]


def rule_collection_track(
    record: ClaimRecord, config: AuditConfig
) -> list[Finding]:
    """Choose the FDCPA (third-party) or FCEUA (original-creditor) track."""
    debt = record.debt
    agency_involved = bool(debt.collection_agency) if debt else False
    provider_is_agency = (
        record.provider is not None
        and record.provider.facility_type is FacilityType.COLLECTION_AGENCY
    )
    if agency_involved or provider_is_agency:
        return [
            Finding(
                code="COLL-TRACK-FDCPA",
                rule="COLL-TRACK",
                severity=Severity.INFO,
                summary=(
                    "Third-party collection activity detected: FDCPA duties apply, "
                    "and FCEUA incorporates FDCPA standards."
                ),
                citation=Citation(
                    "15 U.S.C. § 1692", "Fair Debt Collection Practices Act"
                ),
                facts={
                    "collection_agency": (
                        "recorded" if agency_involved else "not recorded"
                    ),
                    "provider_type": (
                        "collection_agency"
                        if provider_is_agency
                        else (
                            record.provider.facility_type.value
                            if record.provider is not None
                            else "unknown"
                        )
                    ),
                },
            )
        ]
    return [
        Finding(
            code="COLL-TRACK-FCEUA",
            rule="COLL-TRACK",
            severity=Severity.INFO,
            summary=(
                "No third-party collector recorded: treat collection conduct as "
                "original-creditor activity governed by FCEUA."
            ),
            citation=Citation(
                "73 P.S. § 2270.4", "Fair Credit Extension Uniformity Act"
            ),
            facts={"collection_agency": "not recorded"},
        )
    ]


def rule_validation_notice(
    record: ClaimRecord, config: AuditConfig
) -> list[Finding]:
    """FDCPA/FCEUA validation notice timing."""
    debt = record.debt
    if debt is None:
        return []
    collection_activity = (
        bool(debt.collection_agency)
        or record.source_type is SourceType.COLLECTION_LETTER
    )
    if not collection_activity:
        return []

    initial = debt.initial_communication_date or debt.statement_date
    facts = {
        "initial_communication_date": (
            initial.isoformat() if initial is not None else "unknown"
        ),
        "validation_notice_sent": (
            debt.validation_notice_sent.isoformat()
            if debt.validation_notice_sent is not None
            else "not recorded"
        ),
        "deadline_days": str(config.validation_notice_days),
    }
    if debt.validation_notice_sent is None:
        return [
            Finding(
                code="COLL-NO-VALIDATION",
                rule="COLL-VALIDATION",
                severity=Severity.MEDIUM,
                summary=(
                    "Collection activity is recorded but no validation notice date "
                    "is documented."
                ),
                citation=_CITATION_FDCPA,
                facts=facts,
                action=(
                    "Send a written dispute and request verification of the debt."
                ),
                gaps=(
                    "validation notice date",
                    "validation notice content (amount, creditor, dispute rights)",
                ),
            )
        ]
    if initial is None:
        return [
            Finding(
                code="COLL-VALIDATION-UNVERIFIED",
                rule="COLL-VALIDATION",
                severity=Severity.INFO,
                summary=(
                    "Validation notice date recorded, but the initial communication "
                    "date is unknown, so the 5-day window cannot be checked."
                ),
                citation=_CITATION_FDCPA,
                facts=facts,
                gaps=("initial communication date",),
            )
        ]

    deadline = initial + dt.timedelta(days=config.validation_notice_days)
    facts["deadline_date"] = deadline.isoformat()
    if debt.validation_notice_sent > deadline:
        return [
            Finding(
                code="COLL-VALIDATION-LATE",
                rule="COLL-VALIDATION",
                severity=Severity.MEDIUM,
                summary=(
                    "Validation notice appears to have been sent after the 5-day window."
                ),
                citation=_CITATION_FDCPA,
                facts=facts,
                action=(
                    "Preserve envelope and letter dates; raise the late notice in the "
                    "written dispute."
                ),
            )
        ]
    return [
        Finding(
            code="COLL-VALIDATION-TIMELY",
            rule="COLL-VALIDATION",
            severity=Severity.INFO,
            summary="Validation notice appears timely; content still needs review.",
            citation=_CITATION_FDCPA,
            facts=facts,
            gaps=("validation notice content",),
        )
    ]


def rule_no_surprises_act(
    record: ClaimRecord, config: AuditConfig
) -> list[Finding]:
    """NSA applicability and cost-sharing / balance-billing heuristics."""
    provider = record.provider
    if provider is None or not provider.emergency_services:
        return []
    if provider.network_status is NetworkStatus.IN_NETWORK:
        return []
    if provider.network_status is not NetworkStatus.OUT_OF_NETWORK:
        return [
            Finding(
                code="NSA-NETWORK-UNKNOWN",
                rule="NSA",
                severity=Severity.INFO,
                summary=(
                    "Emergency services are recorded, but network status is unknown; "
                    "NSA applicability could not be determined."
                ),
                citation=_CITATION_NSA,
                gaps=("in-network vs out-of-network status",),
            )
        ]

    findings = [
        Finding(
            code="NSA-APPLIES",
            rule="NSA",
            severity=Severity.INFO,
            summary=(
                "Emergency services rendered out of network: NSA balance-billing "
                "and cost-sharing protections apply."
            ),
            citation=_CITATION_NSA,
            facts={
                "emergency_services": "true",
                "network_status": provider.network_status.value,
            },
        )
    ]
    lines = record.service_lines
    if not lines:
        findings.append(
            Finding(
                code="NSA-DATA",
                rule="NSA",
                severity=Severity.INFO,
                summary="NSA applies, but no service lines are available.",
                citation=_CITATION_NSA,
                gaps=("itemized service lines",),
            )
        )
        return findings

    priced = [line for line in lines if line.allowed_cents is not None]
    if not priced:
        findings.append(
            Finding(
                code="NSA-DATA",
                rule="NSA",
                severity=Severity.INFO,
                summary=(
                    "NSA applies, but no allowed amount is recorded to test "
                    "cost-sharing."
                ),
                citation=_CITATION_NSA,
                gaps=("allowed amount / in-network rate", "insurer payment"),
            )
        )
        return findings

    total_allowed = sum(line.allowed_cents or 0 for line in priced)
    resp_lines = [
        line for line in lines if line.patient_resp_cents is not None
    ]
    total_resp = sum(line.patient_resp_cents or 0 for line in resp_lines)
    facts = {
        "total_allowed_cents": str(total_allowed),
        "total_patient_resp_cents": str(total_resp),
        "lines_with_allowed_amount": str(len(priced)),
        "lines_with_patient_responsibility": str(len(resp_lines)),
    }
    ceiling: int | None = None
    if config.nsa_cost_share_ceiling is not None:
        ceiling = int(
            Decimal(total_allowed) * _as_decimal(config.nsa_cost_share_ceiling)
        )
        facts["cost_share_ceiling_cents"] = str(ceiling)

    if total_resp > total_allowed:
        findings.append(
            Finding(
                code="NSA-BALANCE-BILLING",
                rule="NSA",
                severity=Severity.HIGH,
                summary=(
                    "Patient responsibility exceeds the allowed amount, which is "
                    "consistent with balance billing."
                ),
                citation=_CITATION_NSA,
                facts=facts,
                action=(
                    "Request the qualifying payment amount and the in-network "
                    "cost-sharing calculation; dispute the excess."
                ),
            )
        )
    elif ceiling is not None and total_resp > ceiling:
        findings.append(
            Finding(
                code="NSA-COST-SHARING",
                rule="NSA",
                severity=Severity.HIGH,
                summary=(
                    "Patient responsibility exceeds the configured in-network "
                    "cost-sharing ceiling."
                ),
                citation=_CITATION_NSA,
                facts=facts,
                action=(
                    "Request the plan's in-network cost-sharing calculation and "
                    "reprocess the claim."
                ),
            )
        )
    elif len(resp_lines) < len(lines):
        findings.append(
            Finding(
                code="NSA-DATA",
                rule="NSA",
                severity=Severity.INFO,
                summary=(
                    "NSA applies, but patient responsibility is missing on some "
                    "service lines."
                ),
                citation=_CITATION_NSA,
                facts=facts,
                gaps=("patient responsibility for every service line",),
            )
        )
    else:
        findings.append(
            Finding(
                code="NSA-COST-SHARING-OK",
                rule="NSA",
                severity=Severity.INFO,
                summary=(
                    "Recorded patient responsibility does not exceed the allowed "
                    "amount or configured ceiling."
                ),
                citation=_CITATION_NSA,
                facts=facts,
            )
        )
    return findings


def rule_501r_eca(
    record: ClaimRecord, config: AuditConfig
) -> list[Finding]:
    """Nonprofit-hospital ECA timing and financial-assistance moratorium."""
    provider = record.provider
    if provider is None or not provider.nonprofit_hospital:
        return []
    debt = record.debt
    if debt is None:
        return [
            Finding(
                code="501R-DATA",
                rule="501R-ECA",
                severity=Severity.INFO,
                summary=(
                    "Nonprofit hospital recorded, but no billing, ECA or financial "
                    "assistance dates are available."
                ),
                citation=_CITATION_501R,
                gaps=(
                    "billing statement date",
                    "extraordinary collection action date",
                    "financial assistance dates",
                ),
            )
        ]

    collection_present = (
        bool(debt.collection_agency) or debt.eca_date is not None
    )
    findings: list[Finding] = []
    facts = {
        "eca_date": (
            debt.eca_date.isoformat() if debt.eca_date is not None else "not recorded"
        ),
        "eca_type": (
            debt.eca_type.value if debt.eca_type is not None else "unspecified"
        ),
        "statement_date": (
            debt.statement_date.isoformat()
            if debt.statement_date is not None
            else "not recorded"
        ),
        "wait_days": str(config.eca_wait_days),
        "notice_days": str(config.eca_notice_days),
    }

    if debt.financial_assistance_pending and collection_present:
        findings.append(
            Finding(
                code="501R-FAP-MORATORIUM",
                rule="501R-ECA",
                severity=Severity.HIGH,
                summary=(
                    "A financial assistance application is pending while collection "
                    "activity is present; extraordinary collection actions must be "
                    "suspended."
                ),
                citation=_CITATION_501R,
                facts=facts,
                action=(
                    "Notify the hospital in writing that a financial assistance "
                    "application is pending and demand suspension of collection "
                    "activity."
                ),
            )
        )

    if (
        debt.financial_assistance_application_date is not None
        and debt.eca_date is not None
        and debt.eca_date >= debt.financial_assistance_application_date
    ):
        facts["fap_application_date"] = (
            debt.financial_assistance_application_date.isoformat()
        )
        findings.append(
            Finding(
                code="501R-ECA-AFTER-FAP",
                rule="501R-ECA",
                severity=Severity.HIGH,
                summary=(
                    "An extraordinary collection action was initiated on or after "
                    "the financial assistance application date."
                ),
                citation=_CITATION_501R,
                facts=facts,
                action=(
                    "Request written confirmation that the application was "
                    "determined before the ECA, and seek reversal of the action."
                ),
            )
        )

    if debt.eca_date is None:
        if debt.collection_agency:
            findings.append(
                Finding(
                    code="501R-ECA-UNVERIFIED",
                    rule="501R-ECA",
                    severity=Severity.INFO,
                    summary=(
                        "Collection agency activity is recorded for a nonprofit "
                        "hospital, but the ECA date is unknown."
                    ),
                    citation=_CITATION_501R,
                    facts=facts,
                    gaps=("extraordinary collection action date",),
                )
            )
        return findings

    if debt.statement_date is None:
        findings.append(
            Finding(
                code="501R-DATA",
                rule="501R-ECA",
                severity=Severity.INFO,
                summary=(
                    "ECA date recorded, but no billing statement date is available "
                    "to check the 240-day wait."
                ),
                citation=_CITATION_501R,
                facts=facts,
                gaps=("first post-discharge billing statement date",),
            )
        )
        return findings

    earliest = debt.statement_date + dt.timedelta(days=config.eca_wait_days)
    facts["earliest_eca_date"] = earliest.isoformat()
    if debt.eca_date < earliest:
        findings.append(
            Finding(
                code="501R-ECA-PREMATURE",
                rule="501R-ECA",
                severity=Severity.HIGH,
                summary=(
                    "Extraordinary collection action appears to have started before "
                    "the 240-day wait after the billing statement."
                ),
                citation=_CITATION_501R,
                facts=facts,
                action=(
                    "Demand that the hospital reverse the ECA and complete its "
                    "financial assistance determination."
                ),
                gaps=("written ECA notice date (120-day notice)",),
            )
        )
    else:
        findings.append(
            Finding(
                code="501R-ECA-TIMING-OK",
                rule="501R-ECA",
                severity=Severity.INFO,
                summary=(
                    "ECA timing appears to satisfy the 240-day wait; the 120-day "
                    "notice is still unverified."
                ),
                citation=_CITATION_501R,
                facts=facts,
                gaps=("written ECA notice date (120-day notice)",),
            )
        )
    return findings


def rule_mpfs_pricing(
    record: ClaimRecord,
    config: AuditConfig,
    schedule: FeeSchedule | None,
) -> list[Finding]:
    """Flag service lines whose charge is far above a fee-schedule benchmark."""
    if not record.service_lines:
        return []
    if schedule is None:
        return [
            Finding(
                code="MPFS-DATA",
                rule="MPFS",
                severity=Severity.INFO,
                summary=(
                    "No fee schedule configured; the pricing heuristic was not "
                    "evaluated."
                ),
                citation=_CITATION_MPFS,
                gaps=("MPFS fee schedule",),
            )
        ]

    findings: list[Finding] = []
    unmapped: set[str] = set()
    multiple = _as_decimal(config.mpfs_review_multiple)
    for line in record.service_lines:
        rate = schedule.rate_for(line.cpt)
        if rate is None:
            unmapped.add(line.cpt)
            continue
        benchmark = rate * line.units
        if benchmark <= 0:
            continue
        ratio = Decimal(line.charge_cents) / Decimal(benchmark)
        if ratio >= multiple:
            findings.append(
                Finding(
                    code="MPFS-VARIANCE",
                    rule="MPFS",
                    severity=Severity.LOW,
                    summary=(
                        f"Billed charge for CPT {line.cpt} is {ratio:.2f}x the "
                        "configured benchmark."
                    ),
                    citation=_CITATION_MPFS,
                    facts={
                        "cpt": line.cpt,
                        "units": str(line.units),
                        "charge_cents": str(line.charge_cents),
                        "benchmark_cents": str(benchmark),
                        "variance_multiple": f"{ratio:.2f}",
                    },
                    action=(
                        "Compare the itemized charge with the fee schedule and "
                        "request the pricing rationale."
                    ),
                )
            )

    if unmapped:
        findings.append(
            Finding(
                code="MPFS-UNMAPPED",
                rule="MPFS",
                severity=Severity.INFO,
                summary="Some service codes have no configured benchmark.",
                citation=_CITATION_MPFS,
                gaps=tuple(f"benchmark for CPT {cpt}" for cpt in sorted(unmapped)),
            )
        )
    if not findings:
        findings.append(
            Finding(
                code="MPFS-OK",
                rule="MPFS",
                severity=Severity.INFO,
                summary=(
                    "No service line exceeded the configured pricing review "
                    "threshold."
                ),
                citation=_CITATION_MPFS,
                facts={"review_multiple": str(multiple)},
            )
        )
    return findings


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class AuditEngine:
    """Runs the configured rule set over sanitized claim records."""

    def __init__(
        self,
        config: AuditConfig,
        fee_schedule: FeeSchedule | None = None,
    ):
        if not isinstance(config, AuditConfig):
            raise TypeError("config must be an AuditConfig")
        self._config = config
        self._fee_schedule = fee_schedule

    @property
    def config(self) -> AuditConfig:
        return self._config

    def audit(self, record: ClaimRecord) -> AuditReport:
        findings: list[Finding] = []
        findings.extend(rule_statute_of_limitations(record, self._config))
        findings.extend(rule_collection_track(record, self._config))
        findings.extend(rule_validation_notice(record, self._config))
        findings.extend(rule_no_surprises_act(record, self._config))
        findings.extend(rule_501r_eca(record, self._config))
        findings.extend(
            rule_mpfs_pricing(record, self._config, self._fee_schedule)
        )
        return AuditReport(
            record_id=record.record_id,
            as_of=self._config.as_of,
            findings=tuple(findings),
        )

    def audit_many(
        self, records: Iterable[ClaimRecord]
    ) -> tuple[AuditReport, ...]:
        return tuple(self.audit(record) for record in records)
