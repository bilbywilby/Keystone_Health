"""Domain models, Decimal money math, and date utilities."""

from __future__ import annotations

import calendar
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal(value: Any, default: Decimal = ZERO) -> Decimal:
    """Convert a numeric or string value into a 2-decimal USD Decimal."""
    if value is None or value == "":
        return default
    if isinstance(value, Decimal):
        return value.quantize(CENT, rounding=ROUND_HALF_UP)
    try:
        cleaned = str(value).strip().replace("$", "").replace(",", "")
        if not cleaned:
            return default
        return Decimal(cleaned).quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid monetary amount: {value!r}") from exc


def to_bool(value: Any, default: bool = False) -> bool:
    """Coerce flexible JSON/CSV boolean values."""
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y", "on"}:
        return True
    if text in {"false", "0", "no", "n", "off"}:
        return False
    return default


def to_int(value: Any, default: int = 0) -> int:
    """Coerce optional integer values."""
    if value is None or value == "":
        return default
    return int(str(value).strip())


def parse_iso_date(value: Any) -> date | None:
    """Parse YYYY-MM-DD strings or date objects into a date."""
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    return date.fromisoformat(text[:10])


def count_business_days(start: date, end: date) -> int:
    """Count weekdays (Mon-Fri) strictly after `start` up to and including `end`."""
    if end <= start:
        return 0
    days = 0
    cur = start + timedelta(days=1)
    while cur <= end:
        if cur.weekday() < 5:
            days += 1
        cur += timedelta(days=1)
    return days


def add_business_days(start: date, business_days: int) -> date:
    """Add N weekdays (Mon-Fri) to `start`."""
    cur = start
    remaining = max(0, business_days)
    while remaining > 0:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            remaining -= 1
    return cur


def add_years_safe(start: date, years: int) -> date:
    """Add calendar years while safely clamping Feb 29 to Feb 28."""
    try:
        return start.replace(year=start.year + years)
    except ValueError:
        return start.replace(year=start.year + years, day=28)


def add_months_safe(start: date, months: int) -> date:
    """Add calendar months while clamping day to the target month's last day."""
    total_months = start.month - 1 + months
    target_year = start.year + total_months // 12
    target_month = total_months % 12 + 1
    max_day = calendar.monthrange(target_year, target_month)[1]
    return date(target_year, target_month, min(start.day, max_day))


@dataclass
class LetterIdentityContext:
    """Raw PII/contact fields isolated from the audit engine for letter rendering only."""

    patient_name: str = ""
    patient_address: str = ""
    mrn: str = ""
    member_id: str = ""
    account_number: str = ""
    dob: str = ""
    ssn_last4: str = ""
    creditor_name: str = ""
    creditor_address: str = ""
    collector_name: str = ""
    collector_address: str = ""
    provider_name: str = ""
    facility_name: str = ""


@dataclass
class RawClaimInput:
    """Full intake payload prior to PII tokenization."""

    case_id: str
    audit_date: date
    state: str = "PA"
    debt_holder_type: str = "third_party_collector"  # or "first_party_provider"
    hospital_tax_exempt_501c3: bool = False

    # PII fields (tokenized before rule evaluation)
    patient_name: str = ""
    patient_address: str = ""
    mrn: str = ""
    member_id: str = ""
    account_number: str = ""
    dob: str = ""
    ssn_last4: str = ""

    # Counterparties
    creditor_name: str = ""
    creditor_address: str = ""
    collector_name: str = ""
    collector_address: str = ""
    provider_name: str = ""
    facility_name: str = ""
    provider_network_status: str = "out_of_network"  # in_network | out_of_network
    facility_network_status: str = "in_network"
    service_category: str = "non_emergency"  # emergency | post_stabilization | ancillary | air_ambulance | non_emergency

    # Key Dates
    date_of_service: date | None = None
    first_discharge_bill_date: date | None = None
    last_payment_or_default_date: date | None = None
    initial_collection_contact_date: date | None = None
    validation_notice_sent_date: date | None = None
    written_dispute_sent_date: date | None = None
    fap_application_date: date | None = None
    eca_initiated_date: date | None = None
    eca_prior_notice_date: date | None = None
    open_negotiation_start_date: date | None = None

    # Financials (Decimal)
    billed_amount: Decimal = ZERO
    allowed_or_qpa_amount: Decimal = ZERO
    mpfs_benchmark_amount: Decimal = ZERO
    insurance_paid_amount: Decimal = ZERO
    in_network_cost_share: Decimal = ZERO
    agb_cap_amount: Decimal = ZERO
    demanded_amount: Decimal = ZERO
    payments_credited: Decimal = ZERO

    # Conduct & Regulatory Flags
    validation_notice_missing_elements: bool = False
    continued_collection_during_dispute: bool = False
    false_or_misleading_representation: bool = False
    threatened_arrest_or_unlawful_action: bool = False
    threatened_lawsuit_on_time_barred: bool = False
    eca_initiated: bool = False
    fap_policy_disclosed: bool = True
    qpa_disclosed: bool = True
    notice_and_consent_signed: bool = False
    notice_and_consent_voluntary: bool = True
    notice_and_consent_hours_prior: int = 72
    notice_language_top_15_available: bool = True
    idr_batch_line_item_count: int = 1
    duplicate_or_unbundled_charges: Decimal = ZERO
    # PA IRO / Act 68 / Denial & Wage Garnishment fields
    carc_code: str = ""
    rarc_code: str = ""
    denial_notice_date: date | None = None
    internal_appeal_denied_date: date | None = None
    medical_necessity_criteria_cited: bool = True
    erisa_plan_status: str = "unknown"  # fully_insured | self_funded | unknown
    wage_garnishment_threatened: bool = False
    denial_rationale_text: str = ""
    abn_on_file: bool = True
    cpt_code: str = ""
    sol_tolling_days: int = 0
    post_default_payment_or_ack: bool = False
    notes: str = ""
    # Benchmark context (optional; enables plan-year/RA precedence resolver)
    plan_year: int = 0
    rating_area: str = ""
    county: str = ""
    pos_code: str = ""


@dataclass
class SanitizedClaim:
    """PII-tokenized claim representation passed into the rule engine."""

    case_id: str
    audit_date: date
    state: str
    debt_holder_type: str
    hospital_tax_exempt_501c3: bool

    # Salted HMAC-SHA256 tokens (no raw PII)
    patient_token: str
    address_token: str
    mrn_token: str
    member_token: str
    account_token: str
    dob_token: str
    ssn_token: str

    # Non-PII institutional / claim attributes
    provider_network_status: str
    facility_network_status: str
    service_category: str

    date_of_service: date | None
    first_discharge_bill_date: date | None
    last_payment_or_default_date: date | None
    initial_collection_contact_date: date | None
    validation_notice_sent_date: date | None
    written_dispute_sent_date: date | None
    fap_application_date: date | None
    eca_initiated_date: date | None
    eca_prior_notice_date: date | None
    open_negotiation_start_date: date | None

    billed_amount: Decimal
    allowed_or_qpa_amount: Decimal
    mpfs_benchmark_amount: Decimal
    insurance_paid_amount: Decimal
    in_network_cost_share: Decimal
    agb_cap_amount: Decimal
    demanded_amount: Decimal
    payments_credited: Decimal

    validation_notice_missing_elements: bool
    continued_collection_during_dispute: bool
    false_or_misleading_representation: bool
    threatened_arrest_or_unlawful_action: bool
    threatened_lawsuit_on_time_barred: bool
    eca_initiated: bool
    fap_policy_disclosed: bool
    qpa_disclosed: bool
    notice_and_consent_signed: bool
    notice_and_consent_voluntary: bool
    notice_and_consent_hours_prior: int
    notice_language_top_15_available: bool
    idr_batch_line_item_count: int
    duplicate_or_unbundled_charges: Decimal
    carc_code: str = ""
    rarc_code: str = ""
    denial_notice_date: date | None = None
    internal_appeal_denied_date: date | None = None
    medical_necessity_criteria_cited: bool = True
    erisa_plan_status: str = "unknown"
    wage_garnishment_threatened: bool = False
    denial_rationale_text: str = ""
    abn_on_file: bool = True
    cpt_code: str = ""
    sol_tolling_days: int = 0
    post_default_payment_or_ack: bool = False
    notes: str = ""
    # Benchmark context (optional; enables plan-year/RA precedence resolver)
    plan_year: int = 0
    rating_area: str = ""
    county: str = ""
    pos_code: str = ""


@dataclass
class AuditFinding:
    """Single regulatory or billing variance finding emitted by a rule handler."""

    rule_id: str
    category: str
    title: str
    citation: str
    severity: str  # critical | high | medium | low
    description: str
    recommended_action: str
    recommended_template: str | None = None
    potential_overcharge: Decimal = ZERO
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["potential_overcharge"] = str(self.potential_overcharge)
        return data


@dataclass
class AuditReport:
    """Complete sanitized audit output for a single claim."""

    case_id: str
    audit_date: str
    risk_score: int
    risk_band: str
    risk_action: str
    sanitized_tokens: dict[str, str]
    token_audit_log: list[dict[str, str]]
    financial_summary: dict[str, str]
    findings: list[AuditFinding]
    recommended_templates: list[str]
    rules_evaluated: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "audit_date": self.audit_date,
            "risk_score": self.risk_score,
            "risk_band": self.risk_band,
            "risk_action": self.risk_action,
            "sanitized_tokens": self.sanitized_tokens,
            "token_audit_log": self.token_audit_log,
            "financial_summary": self.financial_summary,
            "findings": [f.to_dict() for f in self.findings],
            "recommended_templates": self.recommended_templates,
            "rules_evaluated": self.rules_evaluated,
        }
