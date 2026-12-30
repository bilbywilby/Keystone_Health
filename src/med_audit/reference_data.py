"""Loader for Pennsylvania & Federal healthcare billing reference datasets."""

from __future__ import annotations

import copy
import json
import unicodedata
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

from .models import ZERO, to_decimal


REF_DIR = Path(__file__).resolve().parents[2] / "data" / "reference"


@lru_cache(maxsize=1)
def load_all_reference_data() -> dict[str, Any]:
    """Load all bundled PA & Federal reference JSON datasets."""
    files = {
        "pa_rating_areas": REF_DIR / "pa_rating_areas_and_counties.json",
        "mpfs_benchmarks": REF_DIR / "mpfs_2026_common_cpt_benchmarks.json",
        "carc_rarc": REF_DIR / "carc_rarc_reference.json",
        "regulatory_resources": REF_DIR / "pa_regulatory_resources.json",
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


def rating_area_for_county(county: str | None) -> dict[str, Any]:
    """Deterministically resolve a PA county name or FIPS code to its ACA Rating Area."""
    nfkc = unicodedata.normalize("NFKC", county or "")
    target = " ".join(nfkc.strip().lower().split())
    fips_map = _pa_county_fips_map()
    if target:
        for ra_code, info in load_pa_rating_areas().items():
            for c in info.get("counties", []):
                c_norm = c.strip().lower()
                c_fips = fips_map.get(c_norm)
                if c_norm == target or (c_fips is not None and c_fips == target):
                    return {
                        "found": True,
                        "county": c,
                        "county_fips": c_fips,
                        "rating_area": ra_code,
                        "label": str(info.get("label", "")),
                        "major_systems": [dict(s) for s in info.get("major_systems", [])],
                    }
    return {
        "found": False,
        "county": nfkc.strip(),
        "county_fips": None,
        "rating_area": "UNKNOWN",
        "label": "Unknown / Out-of-State County",
        "major_systems": [],
    }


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
