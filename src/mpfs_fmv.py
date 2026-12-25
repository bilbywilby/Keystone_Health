#!/usr/bin/env python3
"""Medicare Physician Fee Schedule FMV calculator with PA rating-area GPCI data.

Fair Market Value is computed from the three RVU components -- physician work,
practice expense (facility or non-facility), and malpractice -- each weighted
by its geographic index, then multiplied by the conversion factor and an
optional FMV benchmark multiplier.

All arithmetic uses ``Decimal`` (``ROUND_HALF_UP``): four decimal places for
intermediate RVU products, two for dollar amounts.  Standard library only.

The PA county-to-rating-area table and PY2027 GPCI profile are configuration
inputs; verify them against the current CMS GPCI file and PA Insurance
Department filings before production use.  This module is technical tooling,
not legal advice.
"""

from __future__ import annotations

import csv
import unicodedata
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

CENT = Decimal("0.01")
FOUR_DP = Decimal("0.0001")

# Pennsylvania rating-area county map.  Kept as configuration data so a new
# CMS/PID filing can be injected without changing calculation logic.
PA_RATING_AREA_COUNTIES: dict[str, tuple[str, ...]] = {
    "RA1": (
        "Clarion",
        "Crawford",
        "Erie",
        "Forest",
        "McKean",
        "Mercer",
        "Venango",
        "Warren",
    ),
    "RA2": (
        "Cameron",
        "Elk",
        "Potter",
    ),
    "RA3": (
        "Bradford",
        "Carbon",
        "Clinton",
        "Lackawanna",
        "Luzerne",
        "Lycoming",
        "Monroe",
        "Pike",
        "Sullivan",
        "Susquehanna",
        "Wayne",
        "Wyoming",
    ),
    "RA4": (
        "Allegheny",
        "Armstrong",
        "Beaver",
        "Butler",
        "Fayette",
        "Greene",
        "Indiana",
        "Lawrence",
        "Washington",
        "Westmoreland",
    ),
    "RA5": (
        "Bedford",
        "Blair",
        "Cambria",
        "Clearfield",
        "Huntingdon",
        "Jefferson",
        "Somerset",
    ),
    "RA6": (
        "Centre",
        "Columbia",
        "Lehigh",
        "Mifflin",
        "Montour",
        "Northampton",
        "Northumberland",
        "Schuylkill",
        "Snyder",
        "Union",
    ),
    "RA7": (
        "Adams",
        "Berks",
        "Lancaster",
        "York",
    ),
    "RA8": (
        "Bucks",
        "Chester",
        "Delaware",
        "Montgomery",
        "Philadelphia",
    ),
    "RA9": (
        "Cumberland",
        "Dauphin",
        "Franklin",
        "Fulton",
        "Juniata",
        "Lebanon",
        "Perry",
    ),
}


def _to_decimal(value: Decimal | int | float | str, field_name: str) -> Decimal:
    """Convert numeric input to Decimal; reject booleans, NaN/Infinity, and negatives."""
    if isinstance(value, bool):
        raise ValueError(f"{field_name} cannot be a boolean.")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} must be a decimal number.") from exc
    if not dec.is_finite():
        raise ValueError(f"{field_name} must be a finite number.")
    if dec < Decimal("0"):
        raise ValueError(f"{field_name} cannot be negative.")
    return dec


def _quantize_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _quantize_four(value: Decimal) -> Decimal:
    return value.quantize(FOUR_DP, rounding=ROUND_HALF_UP)


_COUNTY_SUFFIX = " county"

_MPFS_HEADER_ALIASES: dict[str, str] = {
    "code": "hcpcs_code",
    "hcpcs": "hcpcs_code",
    "cpt_code": "hcpcs_code",
    "work": "work_rvu",
    "pe_rvu_nonfac": "non_facility_pe_rvu",
    "pe_nonfacility": "non_facility_pe_rvu",
    "non_facility_pe": "non_facility_pe_rvu",
    "pe_rvu_fac": "facility_pe_rvu",
    "pe_facility": "facility_pe_rvu",
    "facility_pe": "facility_pe_rvu",
    "malpractice_rvu": "mp_rvu",
    "mp": "mp_rvu",
}

_GPCI_HEADER_ALIASES: dict[str, str] = {
    "ra_code": "rating_area",
    "ratingarea": "rating_area",
    "area": "rating_area",
    "work": "work_gpci",
    "pe": "pe_gpci",
    "mp": "mp_gpci",
    "malpractice_gpci": "mp_gpci",
    "year": "plan_year",
}


def normalize_county_name(county: str) -> str:
    """Normalize a county for lookup: case, whitespace, punctuation, suffix, diacritics."""
    if not isinstance(county, str):
        raise KeyError(f"Unknown Pennsylvania county {county!r}.")
    text = unicodedata.normalize("NFKD", county)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = (
        text.lower()
        .replace(".", " ")
        .replace("-", " ")
        .replace("'", " ")
        .replace(",", " ")
    )
    text = " ".join(text.split())
    for state_suffix in (" pennsylvania", " pa"):
        if text.endswith(state_suffix):
            text = text[: -len(state_suffix)].strip()
            break
    if text.endswith(_COUNTY_SUFFIX):
        text = text[: -len(_COUNTY_SUFFIX)].strip()
    return text


def _normalized_fieldnames(
    fieldnames: list[str] | None, aliases: dict[str, str]
) -> list[str]:
    normalized: list[str] = []
    for name in fieldnames or []:
        key = "_".join(str(name).strip().lower().split())
        normalized.append(aliases.get(key, key))
    return normalized


def _require_columns(
    fieldnames: list[str], required: tuple[str, ...], *, source: str
) -> None:
    missing = sorted(set(required) - set(fieldnames))
    if missing:
        raise ValueError(
            f"{source} is missing required column(s): {', '.join(missing)}"
        )


def _is_blank_row(row: dict[str, str | None]) -> bool:
    return all(
        value is None or not str(value).strip() for value in row.values()
    )


def _row_value(
    row: dict[str, str | None], column: str, row_index: int, *, source: str
) -> str:
    raw = row.get(column)
    if raw is None or not str(raw).strip():
        raise ValueError(
            f"{source} row {row_index}: missing value for '{column}'."
        )
    return str(raw).strip()


def _row_decimal(
    row: dict[str, str | None], column: str, row_index: int, *, source: str
) -> Decimal:
    raw = _row_value(row, column, row_index, source=source)
    try:
        return _to_decimal(raw, column)
    except ValueError as exc:
        raise ValueError(f"{source} row {row_index}: {exc}") from exc


def _optional_row_decimal(
    row: dict[str, str | None], column: str, row_index: int, *, source: str
) -> Decimal:
    raw = row.get(column)
    if raw is None or not str(raw).strip():
        return Decimal("0")
    return _row_decimal(row, column, row_index, source=source)


@dataclass(frozen=True)
class GPCIMultiplier:
    """Geographic Practice Cost Index multipliers for a rating area."""

    rating_area: str
    work_gpci: Decimal
    pe_gpci: Decimal
    mp_gpci: Decimal
    plan_year: str = "PY2027"

    def __post_init__(self) -> None:
        normalized_ra = self.rating_area.strip().upper()
        if normalized_ra not in PA_RATING_AREA_COUNTIES:
            raise ValueError(
                f"Invalid PA rating area '{self.rating_area}'. Expected RA1 through RA9."
            )
        object.__setattr__(self, "rating_area", normalized_ra)
        object.__setattr__(self, "work_gpci", _to_decimal(self.work_gpci, "work_gpci"))
        object.__setattr__(self, "pe_gpci", _to_decimal(self.pe_gpci, "pe_gpci"))
        object.__setattr__(self, "mp_gpci", _to_decimal(self.mp_gpci, "mp_gpci"))
        if not self.plan_year.strip():
            raise ValueError("plan_year must be non-empty.")

        for attr in ("work_gpci", "pe_gpci", "mp_gpci"):
            if getattr(self, attr) <= Decimal("0"):
                raise ValueError(f"{attr} must be greater than zero.")


DEFAULT_PY2027_PA_GPCIS: dict[str, GPCIMultiplier] = {
    "RA1": GPCIMultiplier("RA1", Decimal("1.000"), Decimal("0.885"), Decimal("0.910")),
    "RA2": GPCIMultiplier("RA2", Decimal("1.000"), Decimal("0.875"), Decimal("0.895")),
    "RA3": GPCIMultiplier("RA3", Decimal("1.000"), Decimal("0.905"), Decimal("0.940")),
    "RA4": GPCIMultiplier("RA4", Decimal("1.000"), Decimal("0.945"), Decimal("1.025")),
    "RA5": GPCIMultiplier("RA5", Decimal("1.000"), Decimal("0.890"), Decimal("0.920")),
    "RA6": GPCIMultiplier("RA6", Decimal("1.000"), Decimal("0.925"), Decimal("0.955")),
    "RA7": GPCIMultiplier("RA7", Decimal("1.000"), Decimal("0.950"), Decimal("0.960")),
    "RA8": GPCIMultiplier("RA8", Decimal("1.018"), Decimal("1.042"), Decimal("1.115")),
    "RA9": GPCIMultiplier("RA9", Decimal("1.000"), Decimal("0.935"), Decimal("0.950")),
}


@dataclass(frozen=True)
class MPFSItem:
    """Relative Value Unit definition for a single CPT/HCPCS code."""

    hcpcs_code: str
    work_rvu: Decimal
    non_facility_pe_rvu: Decimal
    facility_pe_rvu: Decimal
    mp_rvu: Decimal
    description: str = ""

    def __post_init__(self) -> None:
        code = self.hcpcs_code.strip().upper()
        if not code:
            raise ValueError("hcpcs_code must be non-empty.")
        object.__setattr__(self, "hcpcs_code", code)
        object.__setattr__(self, "work_rvu", _to_decimal(self.work_rvu, "work_rvu"))
        object.__setattr__(
            self,
            "non_facility_pe_rvu",
            _to_decimal(self.non_facility_pe_rvu, "non_facility_pe_rvu"),
        )
        object.__setattr__(
            self,
            "facility_pe_rvu",
            _to_decimal(self.facility_pe_rvu, "facility_pe_rvu"),
        )
        object.__setattr__(self, "mp_rvu", _to_decimal(self.mp_rvu, "mp_rvu"))

    def pe_rvu_for_setting(self, is_facility: bool) -> Decimal:
        return self.facility_pe_rvu if is_facility else self.non_facility_pe_rvu


@dataclass(frozen=True)
class FMVCalculationResult:
    """Detailed output of an MPFS Fair Market Value calculation."""

    hcpcs_code: str
    rating_area: str
    plan_year: str
    is_facility: bool
    adjusted_work_rvu: Decimal
    adjusted_pe_rvu: Decimal
    adjusted_mp_rvu: Decimal
    total_adjusted_rvu: Decimal
    conversion_factor: Decimal
    fmv_multiplier: Decimal
    base_mpfs_amount: Decimal
    fair_market_value: Decimal

    def to_dict(self) -> dict[str, str | bool]:
        return {
            "hcpcs_code": self.hcpcs_code,
            "rating_area": self.rating_area,
            "plan_year": self.plan_year,
            "is_facility": self.is_facility,
            "adjusted_work_rvu": str(self.adjusted_work_rvu),
            "adjusted_pe_rvu": str(self.adjusted_pe_rvu),
            "adjusted_mp_rvu": str(self.adjusted_mp_rvu),
            "total_adjusted_rvu": str(self.total_adjusted_rvu),
            "conversion_factor": str(self.conversion_factor),
            "fmv_multiplier": str(self.fmv_multiplier),
            "base_mpfs_amount": str(self.base_mpfs_amount),
            "fair_market_value": str(self.fair_market_value),
        }


@dataclass
class PARatingAreaRegistry:
    """Registry mapping PA rating areas RA1-RA9 and counties to GPCI multipliers."""

    gpcis: dict[str, GPCIMultiplier] = field(
        default_factory=lambda: dict(DEFAULT_PY2027_PA_GPCIS)
    )
    county_to_ra: dict[str, str] = field(init=False)

    def __post_init__(self) -> None:
        mapping: dict[str, str] = {}
        for ra_code, counties in PA_RATING_AREA_COUNTIES.items():
            for county in counties:
                key = normalize_county_name(county)
                if key in mapping and mapping[key] != ra_code:
                    raise ValueError(
                        f"Conflicting rating area mapping for county '{county}'."
                    )
                mapping[key] = ra_code
        self.county_to_ra = mapping

    def get_multiplier(self, ra_code: str) -> GPCIMultiplier:
        normalized = ra_code.strip().upper()
        if normalized not in self.gpcis:
            raise KeyError(f"Rating area '{ra_code}' not registered.")
        return self.gpcis[normalized]

    def resolve_county_ra(self, county: str) -> str:
        cleaned = normalize_county_name(county)
        if not cleaned or cleaned not in self.county_to_ra:
            raise KeyError(f"Unknown Pennsylvania county '{county}'.")
        return self.county_to_ra[cleaned]

    def resolve_rating_area(self, value: str) -> str:
        """Resolve a rating-area code (``RA3``/``ra3``/``3``) or county name to ``RA1``-``RA9``."""
        if not isinstance(value, str):
            raise KeyError(f"Unknown rating area or county {value!r}.")
        code = " ".join(value.strip().upper().split())
        if code in self.gpcis:
            return code
        if code.isdigit() and 1 <= int(code) <= 9:
            return f"RA{int(code)}"
        return self.resolve_county_ra(value)

    def set_multiplier(self, multiplier: GPCIMultiplier) -> None:
        self.gpcis[multiplier.rating_area] = multiplier

    def load_gpci_csv(self, csv_path: Path) -> None:
        """Load rating-area GPCI overrides from CSV.

        Expected columns: rating_area, work_gpci, pe_gpci, mp_gpci, optional plan_year.
        Headers are normalized for case/whitespace, and malformed rows raise with context.
        """
        source = "GPCI CSV"
        with Path(csv_path).open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            reader.fieldnames = _normalized_fieldnames(
                reader.fieldnames, _GPCI_HEADER_ALIASES
            )
            _require_columns(
                reader.fieldnames,
                ("rating_area", "work_gpci", "pe_gpci", "mp_gpci"),
                source=source,
            )
            for row_index, row in enumerate(reader, start=2):
                if _is_blank_row(row):
                    continue
                ra = _row_value(row, "rating_area", row_index, source=source).upper()
                plan_year = (row.get("plan_year") or "PY2027").strip() or "PY2027"
                item = GPCIMultiplier(
                    rating_area=ra,
                    work_gpci=_row_decimal(row, "work_gpci", row_index, source=source),
                    pe_gpci=_row_decimal(row, "pe_gpci", row_index, source=source),
                    mp_gpci=_row_decimal(row, "mp_gpci", row_index, source=source),
                    plan_year=plan_year,
                )
                self.set_multiplier(item)


def calculate_fmv(
    item: MPFSItem,
    gpci: GPCIMultiplier,
    is_facility: bool = False,
    *,
    conversion_factor: Decimal | int | float | str = Decimal("32.3465"),
    fmv_multiplier: Decimal | int | float | str = Decimal("1.0"),
) -> FMVCalculationResult:
    """Compute GPCI-adjusted RVUs, base MPFS fee, and Fair Market Value."""
    cf = _to_decimal(conversion_factor, "conversion_factor")
    fmv_mult = _to_decimal(fmv_multiplier, "fmv_multiplier")
    if cf <= Decimal("0"):
        raise ValueError("conversion_factor must be greater than zero.")
    if fmv_mult <= Decimal("0"):
        raise ValueError("fmv_multiplier must be greater than zero.")

    pe_rvu = item.pe_rvu_for_setting(is_facility=is_facility)

    # Keep full Decimal precision through weighting, summation, and the
    # conversion-factor product; quantize only the exposed output fields.
    weighted_work = item.work_rvu * gpci.work_gpci
    weighted_pe = pe_rvu * gpci.pe_gpci
    weighted_mp = item.mp_rvu * gpci.mp_gpci
    total_rvu_raw = weighted_work + weighted_pe + weighted_mp

    base_amount = _quantize_money(total_rvu_raw * cf)
    fmv_amount = _quantize_money(base_amount * fmv_mult)

    return FMVCalculationResult(
        hcpcs_code=item.hcpcs_code,
        rating_area=gpci.rating_area,
        plan_year=gpci.plan_year,
        is_facility=is_facility,
        adjusted_work_rvu=_quantize_four(weighted_work),
        adjusted_pe_rvu=_quantize_four(weighted_pe),
        adjusted_mp_rvu=_quantize_four(weighted_mp),
        total_adjusted_rvu=_quantize_four(total_rvu_raw),
        conversion_factor=cf,
        fmv_multiplier=fmv_mult,
        base_mpfs_amount=base_amount,
        fair_market_value=fmv_amount,
    )


def load_mpfs_schedule_csv(
    csv_path: Path, *, is_facility: bool | None = None
) -> dict[str, MPFSItem]:
    """Load HCPCS/CPT RVU rows from CSV into a lookup keyed by uppercase code.

    Expected columns: hcpcs_code, work_rvu, non_facility_pe_rvu,
    facility_pe_rvu, mp_rvu, optional description.  Pass ``is_facility`` to
    require only the practice-expense column needed for that setting; the
    unused PE column defaults to zero when absent.
    """
    source = "MPFS schedule CSV"
    required = ["hcpcs_code", "work_rvu", "mp_rvu"]
    if is_facility is None:
        required += ["non_facility_pe_rvu", "facility_pe_rvu"]
    elif is_facility:
        required += ["facility_pe_rvu"]
    else:
        required += ["non_facility_pe_rvu"]

    schedule: dict[str, MPFSItem] = {}
    with Path(csv_path).open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        reader.fieldnames = _normalized_fieldnames(
            reader.fieldnames, _MPFS_HEADER_ALIASES
        )
        _require_columns(reader.fieldnames, tuple(required), source=source)
        for row_index, row in enumerate(reader, start=2):
            if _is_blank_row(row):
                continue
            code = _row_value(row, "hcpcs_code", row_index, source=source)
            non_facility = (
                _row_decimal(
                    row, "non_facility_pe_rvu", row_index, source=source
                )
                if "non_facility_pe_rvu" in required
                else _optional_row_decimal(
                    row, "non_facility_pe_rvu", row_index, source=source
                )
            )
            facility = (
                _row_decimal(row, "facility_pe_rvu", row_index, source=source)
                if "facility_pe_rvu" in required
                else _optional_row_decimal(
                    row, "facility_pe_rvu", row_index, source=source
                )
            )
            mpfs_item = MPFSItem(
                hcpcs_code=code,
                work_rvu=_row_decimal(row, "work_rvu", row_index, source=source),
                non_facility_pe_rvu=non_facility,
                facility_pe_rvu=facility,
                mp_rvu=_row_decimal(row, "mp_rvu", row_index, source=source),
                description=(row.get("description") or "").strip(),
            )
            if mpfs_item.hcpcs_code in schedule:
                raise ValueError(
                    f"{source} row {row_index}: duplicate HCPCS code "
                    f"'{mpfs_item.hcpcs_code}'."
                )
            schedule[mpfs_item.hcpcs_code] = mpfs_item
    return schedule


def calculate_batch_fmv(
    items: Iterable[MPFSItem],
    gpci: GPCIMultiplier,
    is_facility: bool = False,
    *,
    conversion_factor: Decimal | int | float | str = Decimal("32.3465"),
    fmv_multiplier: Decimal | int | float | str = Decimal("1.0"),
) -> list[FMVCalculationResult]:
    """Calculate FMV across an iterable of MPFS items for one rating area."""
    return [
        calculate_fmv(
            item=item,
            gpci=gpci,
            is_facility=is_facility,
            conversion_factor=conversion_factor,
            fmv_multiplier=fmv_multiplier,
        )
        for item in items
    ]


def summarize_by_rating_area(
    item: MPFSItem,
    registry: PARatingAreaRegistry,
    is_facility: bool = False,
    *,
    conversion_factor: Decimal | int | float | str = Decimal("32.3465"),
    fmv_multiplier: Decimal | int | float | str = Decimal("1.0"),
) -> dict[str, FMVCalculationResult]:
    """Compute FMV across all registered rating areas RA1 through RA9."""
    results: dict[str, FMVCalculationResult] = {}
    for ra_code in PA_RATING_AREA_COUNTIES:
        gpci = registry.get_multiplier(ra_code)
        results[ra_code] = calculate_fmv(
            item=item,
            gpci=gpci,
            is_facility=is_facility,
            conversion_factor=conversion_factor,
            fmv_multiplier=fmv_multiplier,
        )
    return results
