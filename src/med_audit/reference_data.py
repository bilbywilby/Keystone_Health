"""Loader for Pennsylvania & Federal healthcare billing reference datasets."""

from __future__ import annotations

import copy
import json
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
from typing import Any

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


def lookup_mpfs_benchmark(cpt_code: str) -> Decimal:
    """Return reference MPFS benchmark USD amount for `cpt_code`, or ZERO if unknown."""
    clean = (cpt_code or "").strip().upper()
    if not clean:
        return ZERO
    codes = load_all_reference_data().get("mpfs_benchmarks", {}).get("codes", {})
    entry = codes.get(clean)
    if not isinstance(entry, dict):
        return ZERO
    return to_decimal(entry.get("mpfs_usd"), ZERO)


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
