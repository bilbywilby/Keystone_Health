"""Loader for Pennsylvania & Federal healthcare billing reference datasets."""

from __future__ import annotations

import json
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
