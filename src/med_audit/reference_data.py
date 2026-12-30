"""Loader for Pennsylvania & Federal healthcare billing reference datasets."""

from __future__ import annotations

import copy
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Mapping

from .models import CENT, ZERO, to_decimal


REF_DIR = Path(__file__).resolve().parents[2] / "data" / "reference"


@lru_cache(maxsize=1)
def load_all_reference_data() -> dict[str, Any]:
    """Load all bundled PA & Federal reference JSON datasets."""
    files = {
        "pa_rating_areas": REF_DIR / "pa_rating_areas_and_counties.json",
        "mpfs_benchmarks": REF_DIR / "mpfs_2026_common_cpt_benchmarks.json",
        "carc_rarc": REF_DIR / "carc_rarc_reference.json",
        "regulatory_resources": REF_DIR / "pa_regulatory_resources.json",
        "fpl_guidelines": REF_DIR / "fpl_2026_guidelines.json",
        # Optional plan-year benchmark overlays (real-world resilience)
        "gpci_by_rating_area": REF_DIR / "gpci_by_rating_area.json",
        "rating_area_benchmarks": REF_DIR / "rating_area_benchmarks.json",
    }
    out: dict[str, Any] = {}
    for key, path in files.items():
        if path.is_file():
            out[key] = json.loads(path.read_text(encoding="utf-8"))
        else:
            out[key] = {}
    return out


def load_pa_rating_areas() -> dict[str, Any]:
    """Return a deep copy of the PA rating areas mapping (RA1-RA9)."""
    return copy.deepcopy(
        load_all_reference_data().get("pa_rating_areas", {}).get("rating_areas", {})
    )


@lru_cache(maxsize=1)
def _pa_county_fips_map() -> dict[str, str]:
    """Map normalized PA county names to their 5-digit Census FIPS codes (42001-42133)."""
    all_counties = sorted(
        county
        for info in load_all_reference_data()
        .get("pa_rating_areas", {})
        .get("rating_areas", {})
        .values()
        for county in info.get("counties", [])
    )
    return {c.strip().lower(): f"42{2 * idx + 1:03d}" for idx, c in enumerate(all_counties)}


_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u2060]")


def _is_confusable_county_input(value: str) -> bool:
    """Return True for inputs that must never be resolved (mixed scripts, non-ASCII digits)."""
    has_ascii_alpha = False
    has_non_ascii_alpha = False
    has_non_ascii_digit = False
    for ch in value:
        cat = unicodedata.category(ch)
        if cat.startswith("C"):
            return True
        if ch.isdigit() and not ("0" <= ch <= "9"):
            has_non_ascii_digit = True
        if ch.isalpha():
            if "a" <= ch.lower() <= "z":
                has_ascii_alpha = True
            else:
                has_non_ascii_alpha = True
    if has_non_ascii_digit:
        return True
    if has_ascii_alpha and has_non_ascii_alpha:
        return True
    return False


def _unknown_county_record(county: object = None) -> dict[str, Any]:
    """Build a fresh, never-shared unknown lookup record."""
    return {
        "found": False,
        "county": county.strip() if isinstance(county, str) else "",
        "county_fips": None,
        "rating_area": "UNKNOWN",
        "label": "Unknown / Out-of-State County",
        "major_systems": [],
    }


def rating_area_for_county(county: str | None) -> dict[str, Any]:
    """Deterministically resolve a PA county name or FIPS code to its ACA Rating Area.

    Fail-closed hardening: non-string/None/bool inputs, confusable or mixed-script
    strings, and non-ASCII digits return the unknown record instead of matching.
    Known lookups return a deep copy so callers cannot mutate cached reference data.
    """
    if county is None or isinstance(county, bool) or not isinstance(county, str):
        return _unknown_county_record(county)
    cleaned = _ZERO_WIDTH_RE.sub("", county)
    if _is_confusable_county_input(cleaned):
        return _unknown_county_record(cleaned)
    nfkc = unicodedata.normalize("NFKC", cleaned)
    target = " ".join(nfkc.strip().lower().split())
    if not target:
        return _unknown_county_record(cleaned)
    fips_map = _pa_county_fips_map()
    for ra_code, info in load_pa_rating_areas().items():
        for c in info.get("counties", []):
            c_norm = c.strip().lower()
            c_fips = fips_map.get(c_norm)
            if c_norm == target or (c_fips is not None and c_fips == target):
                out = copy.deepcopy(info)
                out["found"] = True
                out["county"] = c
                out["county_fips"] = c_fips
                out["rating_area"] = ra_code
                out["label"] = str(info.get("label", ""))
                out["major_systems"] = copy.deepcopy(info.get("major_systems", []))
                return out
    return _unknown_county_record(cleaned)


def _coerce_year(value: object, default: int = 2026) -> int:
    try:
        year = int(str(value).strip())
    except Exception:
        return default
    return year if year in SUPPORTED_PLAN_YEARS else default


def load_benchmark_context() -> dict[str, Any]:
    """Build benchmark precedence tables from bundled reference data.

    Tolerates missing files and supports legacy flat MPFS schema:
      - legacy: mpfs_benchmarks.codes.{CPT}.mpfs_usd (+ optional top-level year)
      - year-keyed: mpfs_benchmarks.by_year.{YYYY}.codes.{CPT}.mpfs_usd
      - optional: mpfs_benchmarks.rating_area_benchmarks.{YYYY}.{RA}.{CPT}
      - optional: mpfs_benchmarks.gpci.{YYYY}.{RA}.{work,pe,mp}
      - optional: conversion_factor / conversion_factors / by_year.*.conversion_factor
    """
    ref = load_all_reference_data().get("mpfs_benchmarks", {})
    if not isinstance(ref, dict):
        ref = {}

    base_mpfs_table: dict[int, dict[str, object]] = {2026: {}, 2027: {}}
    conversion_factors: dict[int, object] = {}

    def _store_code(year: int, cpt: object, entry: object) -> None:
        code = str(cpt).strip().upper()
        if not code:
            return
        if isinstance(entry, dict):
            has_components = all(k in entry for k in ("work_rvu", "mp_rvu")) and (
                "pe_rvu" in entry or "pe_rvu_nonfacility" in entry
            )
            if has_components:
                base_mpfs_table.setdefault(year, {})[code] = dict(entry)
                return
            val = entry.get("mpfs_usd", entry.get("amount", entry.get("non_facility_fee")))
        else:
            val = entry
        if val is not None:
            base_mpfs_table.setdefault(year, {})[code] = val

    legacy_codes = ref.get("codes")
    if isinstance(legacy_codes, dict):
        year = _coerce_year(ref.get("year"), 2026)
        for cpt, entry in legacy_codes.items():
            _store_code(year, cpt, entry)
        cf = ref.get("conversion_factor_non_qp", ref.get("conversion_factor"))
        if cf is not None:
            conversion_factors[year] = cf

    by_year = ref.get("by_year")
    if isinstance(by_year, dict):
        for yk, yv in by_year.items():
            year = _coerce_year(yk, 0)
            if year not in SUPPORTED_PLAN_YEARS or not isinstance(yv, dict):
                continue
            codes = yv.get("codes", yv)
            if not isinstance(codes, dict):
                continue
            for cpt, entry in codes.items():
                _store_code(year, cpt, entry)
            cf = yv.get("conversion_factor_non_qp", yv.get("conversion_factor"))
            if cf is not None:
                conversion_factors[year] = cf

    raw_cfs = ref.get("conversion_factors")
    if isinstance(raw_cfs, dict):
        for yk, cf in raw_cfs.items():
            year = _coerce_year(yk, 0)
            if year in SUPPORTED_PLAN_YEARS:
                conversion_factors[year] = cf

    rating_area_table: dict[int, dict[str, dict[str, object]]] = {}

    def _ingest_rating_area_table(raw: object) -> None:
        if not isinstance(raw, dict):
            return
        # Accept {"2026": {"RA1": {"99214":"..."}}, ...} or {"RA1": {...}} (single-year inferred)
        if all(isinstance(k, str) and k.strip().upper().startswith("RA") for k in raw.keys()):
            # Single-year map keyed by RA; infer year from mpfs file or default 2026.
            inferred = _coerce_year(ref.get("year"), 2026)
            for ra, codes in raw.items():
                if not isinstance(codes, dict):
                    continue
                ra_norm = str(ra).strip().upper()
                for cpt, val in codes.items():
                    code = str(cpt).strip().upper()
                    if not code:
                        continue
                    if isinstance(val, dict):
                        val = val.get("mpfs_usd", val.get("amount", val.get("non_facility_fee")))
                    if val is not None:
                        rating_area_table.setdefault(inferred, {}).setdefault(ra_norm, {})[code] = val
            return
        for yk, areas in raw.items():
            year = _coerce_year(yk, 0)
            if year not in SUPPORTED_PLAN_YEARS or not isinstance(areas, dict):
                continue
            for ra, codes in areas.items():
                if not isinstance(codes, dict):
                    continue
                ra_norm = str(ra).strip().upper()
                for cpt, val in codes.items():
                    code = str(cpt).strip().upper()
                    if not code:
                        continue
                    if isinstance(val, dict):
                        val = val.get("mpfs_usd", val.get("amount", val.get("non_facility_fee")))
                    if val is not None:
                        rating_area_table.setdefault(year, {}).setdefault(ra_norm, {})[code] = val

    _ingest_rating_area_table(ref.get("rating_area_benchmarks"))
    # Standalone optional file: data/reference/rating_area_benchmarks.json
    standalone_ra = load_all_reference_data().get("rating_area_benchmarks", {})
    if isinstance(standalone_ra, dict):
        _ingest_rating_area_table(standalone_ra.get("rating_area_benchmarks", standalone_ra))

    gpci_multiplier_table: dict[int, dict[str, dict[str, object]]] = {}

    def _ingest_gpci(raw: object) -> None:
        if not isinstance(raw, dict):
            return
        if all(isinstance(k, str) and k.strip().upper().startswith("RA") for k in raw.keys()):
            inferred = _coerce_year(ref.get("year"), 2026)
            for ra, row in raw.items():
                if isinstance(row, dict):
                    gpci_multiplier_table.setdefault(inferred, {})[str(ra).strip().upper()] = dict(row)
            return
        for yk, areas in raw.items():
            year = _coerce_year(yk, 0)
            if year not in SUPPORTED_PLAN_YEARS or not isinstance(areas, dict):
                continue
            for ra, row in areas.items():
                if isinstance(row, dict):
                    gpci_multiplier_table.setdefault(year, {})[str(ra).strip().upper()] = dict(row)

    _ingest_gpci(ref.get("gpci"))
    # Standalone optional file: data/reference/gpci_by_rating_area.json
    standalone_gpci = load_all_reference_data().get("gpci_by_rating_area", {})
    if isinstance(standalone_gpci, dict):
        _ingest_gpci(standalone_gpci.get("gpci", standalone_gpci))

    base_mpfs_table = {y: m for y, m in base_mpfs_table.items() if m}
    return {
        "rating_area_table": rating_area_table,
        "base_mpfs_table": base_mpfs_table,
        "gpci_multiplier_table": gpci_multiplier_table,
        "conversion_factors": conversion_factors,
    }


def lookup_mpfs_benchmark(cpt_code: str, plan_year: int | None = None) -> Decimal:
    """Return reference MPFS benchmark USD amount for cpt_code, or ZERO if unknown.

    Backward-compatible: with plan_year=None uses legacy/any-year lookup.
    With plan_year set, prefers that year's table then falls back to other years.
    """
    clean = (cpt_code or "").strip().upper()
    if not clean:
        return ZERO
    ctx = load_benchmark_context()
    base = ctx.get("base_mpfs_table", {})

    def _lookup_year(y: int) -> Decimal:
        table = base.get(y, {})
        if not isinstance(table, dict):
            return ZERO
        entry = table.get(clean)
        if isinstance(entry, dict):
            entry = entry.get("mpfs_usd", entry.get("amount", entry.get("non_facility_fee")))
        dec = _to_benchmark_decimal(entry)
        return dec.quantize(CENT, rounding=ROUND_HALF_UP) if dec is not None else ZERO

    if plan_year in SUPPORTED_PLAN_YEARS:
        # Pinned: do not silently fall back to a different plan year.
        return _lookup_year(int(plan_year))

    for y in (2026, 2027):
        amt = _lookup_year(y)
        if amt > ZERO:
            return amt
    return ZERO


def estimate_fpl_tier(household_size: int, annual_income_usd: Any) -> dict[str, Any]:
    """Compute exact-Decimal 2026 FPL percentage and PA 501(r)/Medicaid screening tier."""
    if household_size < 1:
        raise ValueError("household_size must be >= 1")
    income = to_decimal(annual_income_usd, ZERO)
    if income < ZERO:
        raise ValueError("annual_income_usd must be non-negative")

    fpl_cfg = load_all_reference_data().get("fpl_guidelines", {})
    base = to_decimal(fpl_cfg.get("base_household_1_usd", "15960.00"))
    per_extra = to_decimal(fpl_cfg.get("per_additional_person_usd", "5680.00"))
    fpl_usd = (base + per_extra * Decimal(household_size - 1)).quantize(CENT, rounding=ROUND_HALF_UP)
    pct_fpl = ((income / fpl_usd) * Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)

    if pct_fpl <= Decimal("138.00"):
        tier = "PA_MEDICAID_AND_FREE_CARE_LIKELY"
        note = "<= 138% FPL: Likely eligible for PA Medicaid / CHIP and 501(r) hospital free care."
    elif pct_fpl <= Decimal("200.00"):
        tier = "FAP_FREE_CARE_LIKELY"
        note = "<= 200% FPL: Likely eligible for 501(r) nonprofit hospital free-care / 100% write-off."
    elif pct_fpl <= Decimal("400.00"):
        tier = "FAP_AGB_DISCOUNT_LIKELY"
        note = "200%-400% FPL: Likely eligible for 501(r) sliding-scale / AGB-capped discount."
    else:
        tier = "STANDARD_HARDSHIP_REVIEW"
        note = "> 400% FPL: Check hospital catastrophic / medical-hardship FAP cap and AGB."

    return {
        "household_size": household_size,
        "annual_income_usd": str(income),
        "fpl_100_pct_usd": str(fpl_usd),
        "pct_of_fpl": str(pct_fpl),
        "tier": tier,
        "guidance": note,
    }


# --- Benchmark precedence selection layer (plan-year pinned) ---

SUPPORTED_PLAN_YEARS = (2026, 2027)


@dataclass(frozen=True)
class BenchmarkResolution:
    amount: Decimal
    source: str
    plan_year: int
    rating_area: str | None
    reason: str | None = None


def _to_benchmark_decimal(value: object) -> Decimal | None:
    """Strict Decimal parser for benchmark/numeric inputs.

    Rejects None/bool/float and negative/non-finite values. Accepts Decimal or
    decimal strings/ints. Does NOT quantize (preserves GPCI/RVU/CF precision);
    callers quantize final USD amounts to CENT.
    """
    if value is None or isinstance(value, bool) or isinstance(value, float):
        return None
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not dec.is_finite() or dec < ZERO:
        return None
    return dec


FACILITY_POS_CODES = frozenset({
    "21", "22", "23", "24", "31", "34", "51", "52", "53", "56", "61",
})


def _normalize_pos_code(pos_code: object) -> str:
    if pos_code is None:
        return ""
    s = str(pos_code).strip()
    if not s:
        return ""
    return s.zfill(2) if s.isdigit() else s.upper()


def _select_pe_rvu(entry: Mapping[str, Any], pos_code: object = None) -> tuple[Decimal | None, str, str]:
    """Select facility or non-facility PE RVU using Decimal arithmetic."""
    norm_pos = _normalize_pos_code(pos_code)
    is_facility = norm_pos in FACILITY_POS_CODES
    setting = "facility" if is_facility else "non_facility"
    candidate_keys = (
        ("pe_rvu_facility", "facility_pe_rvu", "pe_rvu", "pe_rvu_nonfacility", "non_facility_pe_rvu")
        if is_facility
        else ("pe_rvu_nonfacility", "non_facility_pe_rvu", "pe_rvu", "pe_rvu_facility", "facility_pe_rvu")
    )
    for key in candidate_keys:
        if key not in entry or entry[key] is None:
            continue
        val = _to_benchmark_decimal(entry[key])
        if val is not None:
            return val, setting, key
    return None, setting, "missing"


def resolve_component_mpfs_amount(
    entry: Mapping[str, Any],
    gpci: Mapping[str, Any],
    conversion_factor: object,
    pos_code: object = None,
) -> tuple[Decimal, dict[str, Any]] | None:
    """Compute CMS component-wise MPFS benchmark with POS-aware PE RVU selection."""
    work_rvu = _to_benchmark_decimal(entry.get("work_rvu"))
    mp_rvu = _to_benchmark_decimal(entry.get("mp_rvu"))
    work_gpci = _to_benchmark_decimal(gpci.get("work"))
    pe_gpci = _to_benchmark_decimal(gpci.get("pe"))
    mp_gpci = _to_benchmark_decimal(gpci.get("mp"))
    cf = _to_benchmark_decimal(conversion_factor)
    if None in (work_rvu, mp_rvu, work_gpci, pe_gpci, mp_gpci, cf):
        return None
    pe_rvu, setting, pe_key = _select_pe_rvu(entry, pos_code=pos_code)
    if pe_rvu is None:
        return None
    raw_total = ((work_rvu * work_gpci) + (pe_rvu * pe_gpci) + (mp_rvu * mp_gpci)) * cf
    amount = raw_total.quantize(CENT, rounding=ROUND_HALF_UP)
    meta = {
        "source": "gpci_mpfs_component",
        "pos_code": _normalize_pos_code(pos_code),
        "setting": setting,
        "pe_rvu_key": pe_key,
        "pe_rvu": str(pe_rvu),
        "conversion_factor": str(cf),
    }
    return amount, meta


def resolve_benchmark_reference(
    *,
    cpt_code: str,
    plan_year: int,
    rating_area: str | None,
    explicit_benchmark: object = None,
    rating_area_table: Mapping[int, Mapping[str, Mapping[str, object]]] | None = None,
    base_mpfs_table: Mapping[int, Mapping[str, object]] | None = None,
    gpci_multiplier_table: Mapping[int, Mapping[str, Mapping[str, object]]] | None = None,
    conversion_factors: Mapping[int, object] | None = None,
    pos_code: object = None,
) -> BenchmarkResolution:
    """Resolve a benchmark amount by deterministic precedence.

    Precedence: explicit override > rating-area table > GPCI/MPFS fallback > 0.00.
    plan_year is pinned at the lookup boundary to prevent 2026/2027 cross-year drift.
    """
    if isinstance(plan_year, bool) or plan_year not in SUPPORTED_PLAN_YEARS:
        raise ValueError(f"Unsupported plan_year: {plan_year!r}")

    normalized_ra = rating_area.strip().upper() if isinstance(rating_area, str) and rating_area.strip() else None
    code = (cpt_code or "").strip().upper()

    explicit_dec = _to_benchmark_decimal(explicit_benchmark)
    if explicit_dec is not None:
        return BenchmarkResolution(
            amount=explicit_dec.quantize(CENT, rounding=ROUND_HALF_UP),
            source="explicit_override",
            plan_year=plan_year,
            rating_area=normalized_ra,
        )

    if rating_area_table and normalized_ra and code:
        ra_entry = (
            rating_area_table.get(plan_year, {})
            .get(normalized_ra, {})
            .get(code)
        )
        ra_dec = _to_benchmark_decimal(ra_entry)
        if ra_dec is not None:
            return BenchmarkResolution(
                amount=ra_dec.quantize(CENT, rounding=ROUND_HALF_UP),
                source="rating_area_table",
                plan_year=plan_year,
                rating_area=normalized_ra,
            )

    base_entry = (base_mpfs_table or {}).get(plan_year, {}).get(code) if code else None
    base_dec = _to_benchmark_decimal(base_entry)

    # Component-wise real MPFS: POS-aware PE RVU selection.
    if isinstance(base_entry, Mapping) and normalized_ra:
        gpci_row = (gpci_multiplier_table or {}).get(plan_year, {}).get(normalized_ra)
        cf = (conversion_factors or {}).get(plan_year)
        if isinstance(gpci_row, Mapping) and cf is not None:
            comp = resolve_component_mpfs_amount(base_entry, gpci_row, cf, pos_code=pos_code)
            if comp is not None:
                amount, _meta = comp
                return BenchmarkResolution(
                    amount=amount,
                    source="gpci_mpfs_component",
                    plan_year=plan_year,
                    rating_area=normalized_ra,
                )

    # Legacy simplified GPCI fallback: base_amount * avg(work,pe,mp) (backward compat).
    if base_dec is not None and normalized_ra:
        gpci_row = (gpci_multiplier_table or {}).get(plan_year, {}).get(normalized_ra)
        if isinstance(gpci_row, Mapping):
            work = _to_benchmark_decimal(gpci_row.get("work"))
            pe = _to_benchmark_decimal(gpci_row.get("pe"))
            mp = _to_benchmark_decimal(gpci_row.get("mp"))
            if work is not None and pe is not None and mp is not None:
                composite = (work + pe + mp) / Decimal("3")
                amount = (base_dec * composite).quantize(CENT, rounding=ROUND_HALF_UP)
                return BenchmarkResolution(
                    amount=amount,
                    source="gpci_mpfs_fallback",
                    plan_year=plan_year,
                    rating_area=normalized_ra,
                )

    # Plan-year pinned base MPFS (no GPCI adjustment available/applied).
    if base_dec is not None:
        return BenchmarkResolution(
            amount=base_dec.quantize(CENT, rounding=ROUND_HALF_UP),
            source="base_mpfs_table",
            plan_year=plan_year,
            rating_area=normalized_ra,
        )

    return BenchmarkResolution(
        amount=ZERO,
        source="missing_fallback",
        plan_year=plan_year,
        rating_area=normalized_ra,
        reason="no_explicit_ra_or_base_match",
    )
