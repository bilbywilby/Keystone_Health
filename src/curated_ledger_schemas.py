"""Zero-dependency dataclass models for Keystone Data Pond curated_ledger records."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal, Union

VarianceTier = Literal["pass", "potential_audit", "critical_overcharge", "unscored"]
AdjudicationStatus = Literal["unadjudicated_variance_only"]


@dataclass(frozen=True)
class CuratedLedgerBase:
    """Common de-identified envelope for every record in curated_ledger/ledger.jsonl."""

    record_hash_id: str
    subject_pseudonym: str
    statute_ref: str
    variance_pct: str
    variance_tier: VarianceTier
    billed_decimal: Decimal
    benchmark_decimal: Decimal
    legal_adjudication_status: AdjudicationStatus = "unadjudicated_variance_only"
    notes: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class FdcpaLedgerRecord(CuratedLedgerBase):
    """15 U.S.C. §§ 1692e–1692g validation, representation, and collector checks."""

    statute_domain: Literal["FDCPA"] = "FDCPA"
    collector_role: Literal["third_party_agency", "debt_buyer", "attorney_collector", "unknown"] = "unknown"
    validation_notice_sent: bool | None = None
    dispute_window_flag: Literal["within_30d", "expired", "unknown"] = "unknown"
    representation_flags: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class NoSurprisesActLedgerRecord(CuratedLedgerBase):
    """42 U.S.C. § 300gg-111 & 45 C.F.R. §§ 149.410, 149.420, 149.510, 149.610."""

    statute_domain: Literal["NSA"] = "NSA"
    service_category: Literal["emergency", "non_emergency_ancillary", "air_ambulance", "other"] = "other"
    qpa_decimal: Decimal | None = None
    idr_eligible: bool | None = None
    balance_bill_prohibited_flag: bool | None = None


@dataclass(frozen=True)
class PaContractLimitationsRecord(CuratedLedgerBase):
    """42 Pa.C.S. § 5525(a) four-year contract limitations and accrual metadata."""

    statute_domain: Literal["PA_5525A"] = "PA_5525A"
    service_date_iso: str = ""
    accrual_date_iso: str = ""
    limitations_window_years: int = 4
    tolling_indicator: Literal["none", "claimed", "unknown"] = "unknown"


@dataclass(frozen=True)
class FceuaLedgerRecord(CuratedLedgerBase):
    """73 P.S. § 2270.4 Pennsylvania Fair Credit Extension Uniformity Act markers."""

    statute_domain: Literal["FCEUA"] = "FCEUA"
    incorporates_fdcpa: bool = True
    unfair_practice_codes: tuple[str, ...] = field(default_factory=tuple)
    state_action_ref: str = ""


@dataclass(frozen=True)
class Irc501rLedgerRecord(CuratedLedgerBase):
    """26 U.S.C. § 501(r) nonprofit hospital FAP, billing, and ECA guardrails."""

    statute_domain: Literal["IRC_501R"] = "IRC_501R"
    hospital_org_hash: str = ""
    fap_screening_status: Literal["screened", "pending", "not_documented", "unknown"] = "unknown"
    eca_flag: Literal["none_observed", "potential_eca", "unknown"] = "unknown"
    agb_cap_decimal: Decimal | None = None


CuratedLedgerRecord = Union[
    FdcpaLedgerRecord,
    NoSurprisesActLedgerRecord,
    PaContractLimitationsRecord,
    FceuaLedgerRecord,
    Irc501rLedgerRecord,
]
