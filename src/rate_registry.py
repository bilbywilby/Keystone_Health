#!/usr/bin/env python3
"""Verified rate-table and GPCI registry with benchmark-relative variance flags.

Provides:

* ``RateTable`` -- deterministic ``sample_rates.json`` loader with provenance
  metadata, per-code MPFS entries, and strict validation (required fields,
  non-negative rates, date ordering, duplicate keys).
* ``GpciRegistry`` -- PA rating-area GPCI entries carrying an explicit
  ``verification_status``; unverified areas fail loudly instead of silently
  defaulting to ``1.0``.
* ``VarianceThresholds`` / ``evaluate_benchmark_variance`` -- configurable
  ratio bands with an attached benchmark source, amount, ratio, and GPCI status.
* ``evaluate_rate_variance`` -- wires a rate entry and GPCI entry into a
  benchmark comparison, returning ``UNABLE_TO_ASSESS`` when no rate exists.

All money is ``Decimal`` quantized to cents with ``ROUND_HALF_UP``.  Standard
library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from src.audit_types import money

SCHEMA_VERSION = "1.0"
CENT = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")
UNABLE_TO_ASSESS = "UNABLE_TO_ASSESS"
VALID_GPCI_STATUSES: frozenset[str] = frozenset(
    {"verified", "unverified", "estimated"}
)
PA_RATING_AREAS: tuple[str, ...] = tuple(f"RA{i}" for i in range(1, 10))


class RateRegistryError(ValueError):
    """Raised when a rate table or GPCI registry entry is invalid."""


class UnverifiedGpciError(RateRegistryError):
    """Raised when a rating area's GPCI values are not verified."""


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RateRegistryError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_decimal(value: object, field_name: str) -> Decimal:
    if isinstance(value, bool):
        raise RateRegistryError(f"{field_name} must be a decimal")
    try:
        parsed = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise RateRegistryError(f"{field_name} must be a decimal") from exc
    if not parsed.is_finite():
        raise RateRegistryError(f"{field_name} must be finite")
    return parsed


def _require_rate(value: object, field_name: str) -> Decimal:
    parsed = money(_require_decimal(value, field_name))
    if parsed < Decimal("0.00"):
        raise RateRegistryError(f"{field_name} cannot be negative")
    return parsed


def _require_date(value: object, field_name: str) -> dt.date:
    if isinstance(value, dt.datetime):
        raise RateRegistryError(f"{field_name} must be a date, not a datetime")
    if isinstance(value, dt.date):
        return value
    if not isinstance(value, str):
        raise RateRegistryError(f"{field_name} must be an ISO-8601 date")
    try:
        parsed = dt.date.fromisoformat(value)
    except ValueError as exc:
        raise RateRegistryError(f"{field_name} must be an ISO-8601 date") from exc
    if parsed.isoformat() != value:
        raise RateRegistryError(f"{field_name} must be an ISO-8601 date (YYYY-MM-DD)")
    return parsed


@dataclass(frozen=True)
class RateTableMetadata:
    schema_version: str
    rate_year: str
    jurisdiction: str
    generated_at: str
    conversion_factor: Decimal
    source_notes: str = ""

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise RateRegistryError(
                f"unsupported rate table schema_version {self.schema_version!r}; "
                f"expected {SCHEMA_VERSION!r}"
            )
        for name in ("schema_version", "rate_year", "jurisdiction", "generated_at"):
            _require_text(getattr(self, name), name)
        object.__setattr__(self, "jurisdiction", self.jurisdiction.upper())
        conversion = _require_decimal(self.conversion_factor, "conversion_factor")
        if conversion <= Decimal("0"):
            raise RateRegistryError("conversion_factor must be greater than zero")
        object.__setattr__(self, "conversion_factor", conversion)
        if not isinstance(self.source_notes, str):
            raise RateRegistryError("source_notes must be a string")


@dataclass(frozen=True)
class RateEntry:
    code: str
    base_rate: Decimal
    facility_rate: Decimal
    non_facility_rate: Decimal
    rvu_work: Decimal
    rvu_pe_facility: Decimal
    rvu_pe_non_facility: Decimal
    rvu_mp: Decimal
    effective_date: dt.date
    source_ref: str
    expiration_date: dt.date | None = None

    def __post_init__(self) -> None:
        code = _require_text(self.code, "code").upper()
        object.__setattr__(self, "code", code)
        for name in (
            "base_rate",
            "facility_rate",
            "non_facility_rate",
        ):
            object.__setattr__(self, name, _require_rate(getattr(self, name), name))
        for name in (
            "rvu_work",
            "rvu_pe_facility",
            "rvu_pe_non_facility",
            "rvu_mp",
        ):
            object.__setattr__(
                self, name, _require_rate(getattr(self, name), name)
            )
        effective = _require_date(self.effective_date, "effective_date")
        object.__setattr__(self, "effective_date", effective)
        if self.expiration_date is not None:
            expiration = _require_date(self.expiration_date, "expiration_date")
            if expiration < effective:
                raise RateRegistryError(
                    "expiration_date cannot precede effective_date"
                )
            object.__setattr__(self, "expiration_date", expiration)
        object.__setattr__(self, "source_ref", _require_text(self.source_ref, "source_ref"))

    def is_effective_on(self, service_date: dt.date) -> bool:
        if service_date < self.effective_date:
            return False
        if self.expiration_date is not None and service_date > self.expiration_date:
            return False
        return True

    def expected_rates(
        self, conversion_factor: Decimal
    ) -> tuple[Decimal, Decimal, Decimal]:
        """Derive (base, facility, non-facility) from RVUs and the conversion factor."""
        professional = (self.rvu_work + self.rvu_mp) * conversion_factor
        facility = professional + self.rvu_pe_facility * conversion_factor
        non_facility = professional + self.rvu_pe_non_facility * conversion_factor
        return (
            money(professional),
            money(facility),
            money(non_facility),
        )

    def reconciliation_errors(self, conversion_factor: Decimal) -> list[str]:
        expected = self.expected_rates(conversion_factor)
        actual = (self.base_rate, self.facility_rate, self.non_facility_rate)
        names = ("base_rate", "facility_rate", "non_facility_rate")
        return [
            f"{name}: stored {stored} != RVU-derived {derived}"
            for name, stored, derived in zip(names, actual, expected)
            if stored != derived
        ]


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise RateRegistryError(f"duplicate JSON key: {key!r}")
        out[key] = value
    return out


@dataclass(frozen=True)
class RateTable:
    metadata: RateTableMetadata
    rates: dict[str, RateEntry] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.rates:
            raise RateRegistryError("rate table must contain at least one rate")

    @classmethod
    def from_dict(cls, data: object) -> "RateTable":
        if not isinstance(data, dict):
            raise RateRegistryError("rate table root must be a JSON object")
        unknown = sorted(set(data) - {"metadata", "rates"})
        if unknown:
            raise RateRegistryError(f"unexpected top-level keys: {', '.join(unknown)}")
        if "metadata" not in data or "rates" not in data:
            raise RateRegistryError("rate table requires 'metadata' and 'rates'")

        meta_raw = data["metadata"]
        if not isinstance(meta_raw, dict):
            raise RateRegistryError("metadata must be an object")
        try:
            metadata = RateTableMetadata(**meta_raw)
        except TypeError as exc:
            raise RateRegistryError(f"metadata: {exc}") from exc

        rates_raw = data["rates"]
        if not isinstance(rates_raw, dict) or not rates_raw:
            raise RateRegistryError("rates must be a non-empty object")

        entries: dict[str, RateEntry] = {}
        for raw_code, entry_raw in rates_raw.items():
            code = _require_text(raw_code, "rate code").upper()
            if not isinstance(entry_raw, dict):
                raise RateRegistryError(f"rates[{code}] must be an object")
            if "code" in entry_raw:
                raise RateRegistryError(
                    f"rates[{code}] must not repeat 'code'; use the object key"
                )
            try:
                entry = RateEntry(code=code, **entry_raw)
            except TypeError as exc:
                raise RateRegistryError(f"rates[{code}]: {exc}") from exc
            entries[code] = entry

        for code, entry in entries.items():
            errors = entry.reconciliation_errors(metadata.conversion_factor)
            if errors:
                raise RateRegistryError(
                    f"rates[{code}] does not reconcile with RVUs x conversion_factor: "
                    + "; ".join(errors)
                )

        return cls(metadata=metadata, rates=entries)

    @classmethod
    def load(cls, path: str | Path) -> "RateTable":
        raw = Path(path).read_text(encoding="utf-8")
        try:
            data = json.loads(raw, object_pairs_hook=_no_duplicate_keys)
        except json.JSONDecodeError as exc:
            raise RateRegistryError(f"invalid rate table JSON: {exc}") from exc
        return cls.from_dict(data)

    def get(self, code: str, service_date: dt.date | None = None) -> RateEntry:
        normalized = _require_text(code, "code").upper()
        entry = self.rates.get(normalized)
        if entry is None:
            raise RateRegistryError(f"no rate for code {normalized!r}")
        if service_date is not None and not entry.is_effective_on(service_date):
            raise RateRegistryError(
                f"rate for {normalized!r} is not effective on {service_date.isoformat()}"
            )
        return entry

    def sha256(self) -> str:
        """Canonical digest of the table for provenance / manifest pinning."""
        payload = {
            "metadata": {
                "schema_version": self.metadata.schema_version,
                "rate_year": self.metadata.rate_year,
                "jurisdiction": self.metadata.jurisdiction,
                "generated_at": self.metadata.generated_at,
                "conversion_factor": format(self.metadata.conversion_factor, "f"),
                "source_notes": self.metadata.source_notes,
            },
            "rates": {
                code: {
                    "base_rate": format(entry.base_rate, "f"),
                    "facility_rate": format(entry.facility_rate, "f"),
                    "non_facility_rate": format(entry.non_facility_rate, "f"),
                    "rvu_work": format(entry.rvu_work, "f"),
                    "rvu_pe_facility": format(entry.rvu_pe_facility, "f"),
                    "rvu_pe_non_facility": format(entry.rvu_pe_non_facility, "f"),
                    "rvu_mp": format(entry.rvu_mp, "f"),
                    "effective_date": entry.effective_date.isoformat(),
                    "expiration_date": (
                        entry.expiration_date.isoformat()
                        if entry.expiration_date is not None
                        else None
                    ),
                    "source_ref": entry.source_ref,
                }
                for code, entry in sorted(self.rates.items())
            },
        }
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class GpciEntry:
    rating_area: str
    gpci_work: Decimal
    gpci_pe: Decimal
    gpci_mp: Decimal
    effective_year: str
    verification_status: str = "unverified"
    source_ref: str = ""
    mac: str | None = None
    locality_number: str | None = None
    work_gpci_floor_applied: bool | None = None

    def __post_init__(self) -> None:
        rating_area = _require_text(self.rating_area, "rating_area").upper()
        if rating_area not in PA_RATING_AREAS:
            raise RateRegistryError(
                f"rating_area must be one of RA1-RA9, got {rating_area!r}"
            )
        object.__setattr__(self, "rating_area", rating_area)
        for name in ("gpci_work", "gpci_pe", "gpci_mp"):
            value = _require_decimal(getattr(self, name), name)
            if value <= Decimal("0"):
                raise RateRegistryError(f"{name} must be greater than zero")
            object.__setattr__(self, name, value)
        object.__setattr__(
            self, "effective_year", _require_text(self.effective_year, "effective_year")
        )
        status = _require_text(self.verification_status, "verification_status").lower()
        if status not in VALID_GPCI_STATUSES:
            raise RateRegistryError(
                f"verification_status must be one of {sorted(VALID_GPCI_STATUSES)}"
            )
        object.__setattr__(self, "verification_status", status)
        for name in ("mac", "locality_number"):
            raw = getattr(self, name)
            if raw is not None:
                object.__setattr__(self, name, _require_text(raw, name))
        if (
            self.work_gpci_floor_applied is not None
            and not isinstance(self.work_gpci_floor_applied, bool)
        ):
            raise RateRegistryError("work_gpci_floor_applied must be a bool or None")
        if status == "verified":
            # RA1-RA9 are ACA rating areas, not Medicare localities: a verified
            # CMS GPCI value must name its MAC/locality and its work-GPCI basis.
            if self.mac is None or self.locality_number is None:
                raise RateRegistryError(
                    "verified GPCI requires mac and locality_number "
                    "(RA1-RA9 are ACA rating areas, not Medicare localities)"
                )
            if self.work_gpci_floor_applied is None:
                raise RateRegistryError(
                    "verified GPCI requires work_gpci_floor_applied to record "
                    "whether the CMS work-GPCI floor was applied"
                )

    @property
    def is_verified(self) -> bool:
        return self.verification_status == "verified"

    @property
    def medicare_locality_key(self) -> str | None:
        if self.mac is None or self.locality_number is None:
            return None
        return f"{self.mac}:{self.locality_number}"


@dataclass(frozen=True)
class GpciRegistry:
    entries: dict[str, GpciEntry] = field(default_factory=dict)

    @classmethod
    def from_list(cls, items: list[object]) -> "GpciRegistry":
        if not isinstance(items, list) or not items:
            raise RateRegistryError("GPCI registry must be a non-empty list")
        entries: dict[str, GpciEntry] = {}
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                raise RateRegistryError(f"gpci[{idx}] must be an object")
            try:
                entry = GpciEntry(**item)
            except TypeError as exc:
                raise RateRegistryError(f"gpci[{idx}]: {exc}") from exc
            if entry.rating_area in entries:
                raise RateRegistryError(
                    f"duplicate GPCI entry for {entry.rating_area}"
                )
            entries[entry.rating_area] = entry
        return cls(entries=entries)

    def get(self, rating_area: str, *, require_verified: bool = True) -> GpciEntry:
        code = _require_text(rating_area, "rating_area").upper()
        entry = self.entries.get(code)
        if entry is None:
            raise RateRegistryError(f"no GPCI entry for rating area {code!r}")
        if require_verified and not entry.is_verified:
            raise UnverifiedGpciError(
                f"GPCI values for {code} are {entry.verification_status!r}, not verified"
            )
        return entry


@dataclass(frozen=True)
class VarianceThresholds:
    pass_max_ratio: Decimal = Decimal("0.15")
    audit_min_ratio: Decimal = Decimal("0.15")
    critical_min_ratio: Decimal = Decimal("0.40")

    def __post_init__(self) -> None:
        for name in ("pass_max_ratio", "audit_min_ratio", "critical_min_ratio"):
            parsed = _require_decimal(getattr(self, name), name)
            if parsed < Decimal("0"):
                raise RateRegistryError(f"{name} cannot be negative")
            object.__setattr__(self, name, parsed)
        if not (
            self.pass_max_ratio
            <= self.audit_min_ratio
            <= self.critical_min_ratio
        ):
            raise RateRegistryError(
                "thresholds must satisfy pass_max <= audit_min <= critical_min"
            )

    def classify(self, variance_ratio: Decimal) -> str:
        if variance_ratio > self.critical_min_ratio:
            return "CRITICAL_VARIANCE"
        if variance_ratio >= self.audit_min_ratio:
            return "POTENTIAL_AUDIT"
        return "PASS"


@dataclass(frozen=True)
class BenchmarkVarianceResult:
    benchmark_source: str
    benchmark_amount: Decimal | None
    actual_amount: Decimal
    variance_amount: Decimal | None
    variance_ratio: Decimal | None
    flag: str
    gpci_status: str = "not_applicable"


def evaluate_benchmark_variance(
    *,
    actual_amount: Decimal | int | str,
    benchmark_amount: Decimal | int | str,
    benchmark_source: str,
    thresholds: VarianceThresholds = VarianceThresholds(),
    gpci_status: str = "not_applicable",
) -> BenchmarkVarianceResult:
    """Classify ``actual`` against a named benchmark using relative variance."""
    actual = money(actual_amount)
    if actual < Decimal("0.00"):
        raise RateRegistryError("actual_amount cannot be negative")
    benchmark = money(benchmark_amount)
    source = _require_text(benchmark_source, "benchmark_source")
    if benchmark <= Decimal("0.00"):
        return BenchmarkVarianceResult(
            benchmark_source=source,
            benchmark_amount=benchmark,
            actual_amount=actual,
            variance_amount=None,
            variance_ratio=None,
            flag=UNABLE_TO_ASSESS,
            gpci_status=gpci_status,
        )

    variance = (actual - benchmark).quantize(CENT, rounding=ROUND_HALF_UP)
    ratio = (variance / benchmark).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
    return BenchmarkVarianceResult(
        benchmark_source=_require_text(benchmark_source, "benchmark_source"),
        benchmark_amount=benchmark,
        actual_amount=actual,
        variance_amount=variance,
        variance_ratio=ratio,
        flag=thresholds.classify(ratio),
        gpci_status=gpci_status,
    )


def evaluate_rate_variance(
    *,
    rate_table: RateTable,
    gpci_registry: GpciRegistry,
    code: str,
    actual_amount: Decimal | int | str,
    rating_area: str,
    is_facility: bool = False,
    service_date: dt.date | None = None,
    thresholds: VarianceThresholds = VarianceThresholds(),
    require_verified_gpci: bool = True,
) -> BenchmarkVarianceResult:
    """Wire a rate entry and GPCI entry into a benchmark-relative variance result.

    A missing/expired rate yields ``UNABLE_TO_ASSESS`` (never ``PASS``).  An
    unverified GPCI raises unless ``require_verified_gpci=False``.
    """
    actual = money(actual_amount)
    if actual < Decimal("0.00"):
        raise RateRegistryError("actual_amount cannot be negative")
    try:
        entry = rate_table.get(code, service_date)
    except RateRegistryError as exc:
        return BenchmarkVarianceResult(
            benchmark_source=f"no assessable rate for {code!r}: {exc}",
            benchmark_amount=None,
            actual_amount=actual,
            variance_amount=None,
            variance_ratio=None,
            flag=UNABLE_TO_ASSESS,
            gpci_status="not_evaluated",
        )

    gpci = gpci_registry.get(rating_area, require_verified=require_verified_gpci)
    pe_rvu = entry.rvu_pe_facility if is_facility else entry.rvu_pe_non_facility
    weighted_rvu = (
        entry.rvu_work * gpci.gpci_work
        + pe_rvu * gpci.gpci_pe
        + entry.rvu_mp * gpci.gpci_mp
    )
    benchmark = (weighted_rvu * rate_table.metadata.conversion_factor).quantize(
        CENT, rounding=ROUND_HALF_UP
    )

    source = (
        f"MPFS:{entry.source_ref}:{entry.code}:GPCI:{gpci.rating_area}:"
        f"{gpci.effective_year}:{gpci.verification_status}"
    )
    return evaluate_benchmark_variance(
        actual_amount=actual,
        benchmark_amount=benchmark,
        benchmark_source=source,
        thresholds=thresholds,
        gpci_status=gpci.verification_status,
    )
