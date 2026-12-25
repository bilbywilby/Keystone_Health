#!/usr/bin/env python3
"""Shared claim, violation, and pricing primitives for the audit engine.

This module is the leaf of the audit dependency graph: it imports no other
``src.*`` module.  ``audit_engine`` and ``sb1071_ncci_rules`` both build on it,
which keeps the monorepo DAG acyclic.

All money is ``Decimal`` quantized to cents with ``ROUND_HALF_UP``.  Standard
library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import calendar
import datetime as dt
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Any, Protocol

SOL_YEARS = 4
PRICE_VARIANCE_RATIO = Decimal("3.0")
TWO_PLACES = Decimal("0.01")

PA_PY2027_GPCI_MULTIPLIERS: dict[str, Decimal] = {
    "RA1": Decimal("1.042"),
    "RA2": Decimal("0.985"),
    "RA3": Decimal("1.012"),
    "RA4": Decimal("0.978"),
    "RA5": Decimal("0.994"),
    "RA6": Decimal("0.965"),
    "RA7": Decimal("1.028"),
    "RA8": Decimal("0.971"),
    "RA9": Decimal("1.005"),
}


class ClaimStatus(str, Enum):
    PASS = "PASS"
    POTENTIAL_AUDIT = "POTENTIAL_AUDIT"
    CRITICAL_OVERCHARGE = "CRITICAL_OVERCHARGE"
    FLAGGED = "FLAGGED"


class NetworkStatus(str, Enum):
    IN_NETWORK = "IN_NETWORK"
    OUT_OF_NETWORK = "OUT_OF_NETWORK"
    UNKNOWN = "UNKNOWN"


class CollectorType(str, Enum):
    THIRD_PARTY = "THIRD_PARTY"
    FIRST_PARTY = "FIRST_PARTY"
    NONE = "NONE"


def money(value: Decimal | int | str) -> Decimal:
    if isinstance(value, bool):
        raise TypeError("boolean is not a monetary amount")
    decimal_value = value if isinstance(value, Decimal) else Decimal(str(value))
    if not decimal_value.is_finite():
        raise ValueError("monetary amount must be finite")
    return decimal_value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def add_years_clamped(start_date: dt.date, years: int) -> dt.date:
    target_year = start_date.year + years
    last_day = calendar.monthrange(target_year, start_date.month)[1]
    return dt.date(target_year, start_date.month, min(start_date.day, last_day))


def get_pa_py2027_multiplier(rating_area: str) -> Decimal:
    code = rating_area.strip().upper()
    if code not in PA_PY2027_GPCI_MULTIPLIERS:
        raise ValueError(f"Unsupported PA PY2027 rating area: {rating_area}")
    return PA_PY2027_GPCI_MULTIPLIERS[code]


def calculate_fmv(
    base_rate: Decimal,
    gpci_multiplier: Decimal,
    modifier: Decimal = Decimal("1.0"),
) -> Decimal:
    return money(
        Decimal(str(base_rate))
        * Decimal(str(gpci_multiplier))
        * Decimal(str(modifier))
    )


@dataclass(frozen=True)
class ClaimRecord:
    claim_id: str
    service_date: dt.date
    audit_date: dt.date
    billed_amount: Decimal
    paid_amount: Decimal
    patient_responsibility: Decimal
    mpfs_base_rate: Decimal
    rating_area: str = "RA3"
    county: str | None = None
    is_facility: bool = False
    work_rvu: Decimal | None = None
    pe_rvu_non_facility: Decimal | None = None
    pe_rvu_facility: Decimal | None = None
    mp_rvu: Decimal | None = None
    conversion_factor: Decimal = Decimal("32.3465")
    modifier: Decimal = Decimal("1.0")
    network_status: NetworkStatus = NetworkStatus.UNKNOWN
    is_emergency_service: bool = False
    at_in_network_facility: bool = False
    is_nonprofit_hospital: bool = False
    eca_initiated: bool = False
    fap_determination_complete: bool = True
    collector_type: CollectorType = CollectorType.NONE
    # Optional CARC / EOB fields (backward-compatible defaults).
    allowed_amount: Decimal | None = None
    carc_codes: tuple[str, ...] = ()
    carc_adjustments: tuple[Any, ...] = ()
    denial_reason_text: str = ""
    rules_version: str = ""
    audit_run_id: str = ""


@dataclass(frozen=True)
class AuditViolation:
    rule_id: str
    citation: str
    severity: str
    message: str


@dataclass
class AuditResult:
    claim_id: str
    status: ClaimStatus
    fmv_amount: Decimal
    variance_ratio: Decimal
    variance_pct: Decimal
    violations: list[AuditViolation] = field(default_factory=list)
    rating_area: str = ""
    # Additive CARC/rule metadata (defaults preserve existing callers).
    carc_findings: list[dict[str, Any]] = field(default_factory=list)
    rules_version: str = ""
    audit_run_id: str = ""
    date_of_service: str = ""


class AuditRule(Protocol):
    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None: ...
