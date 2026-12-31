#!/usr/bin/env python3
"""Validate bundled PA/CMS reference fixtures before app or test use.

This tool deliberately fails closed when required datasets are missing or
structurally invalid. It is offline-only and uses only Python stdlib.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"

REQUIRED = (
    "pa_rating_areas_and_counties.json",
    "mpfs_2026_common_cpt_benchmarks.json",
    "gpci_by_rating_area.json",
    "fpl_2026_guidelines.json",
    "rating_areas_2026.json",
    "rating_areas_2027.json",
    "rating_area_drift_2026_2027_allowlist.json",
    "carc_rarc_reference.json",
    "pa_regulatory_resources.json",
)


def fail(message: str) -> int:
    print(f"reference-integrity [FAIL]: {message}", file=sys.stderr)
    return 1


def main() -> int:
    if not REF.is_dir():
        return fail(f"missing reference directory: {REF}")

    loaded: dict[str, object] = {}
    for name in REQUIRED:
        path = REF / name
        if not path.is_file():
            return fail(f"missing required fixture: {name}")
        try:
            with path.open("r", encoding="utf-8") as handle:
                loaded[name] = json.load(handle)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            return fail(f"invalid JSON in {name}: {exc}")

    ra = loaded["pa_rating_areas_and_counties.json"]
    if not isinstance(ra, dict) or not isinstance(ra.get("rating_areas"), dict):
        return fail("pa_rating_areas_and_counties.json lacks rating_areas")

    rating_areas = ra["rating_areas"]
    if set(rating_areas) != {f"RA{i}" for i in range(1, 10)}:
        return fail("PA rating-area set must contain exactly RA1 through RA9")

    counties: list[str] = []
    for ra_code, ra_data in rating_areas.items():
        if not isinstance(ra_data, dict) or not isinstance(ra_data.get("counties"), list):
            return fail(f"{ra_code} lacks a counties list")
        counties.extend(str(name) for name in ra_data["counties"])

    if len(counties) != 67 or len(set(counties)) != 67:
        return fail("Pennsylvania rating-area fixture must contain 67 unique counties")

    mpfs = loaded["mpfs_2026_common_cpt_benchmarks.json"]
    if not isinstance(mpfs, dict) or not isinstance(mpfs.get("codes"), dict):
        return fail("MPFS benchmark fixture lacks codes")
    if not mpfs["codes"]:
        return fail("MPFS benchmark fixture contains no CPT/HCPCS rows")

    for name in ("carc_rarc_reference.json", "pa_regulatory_resources.json"):
        payload = loaded[name]
        if not isinstance(payload, dict) or not payload:
            return fail(f"{name} must contain a non-empty object")

    print("reference-integrity [PASS]: 67 counties, RA1–RA9, MPFS, CARC/RARC, and regulatory fixtures valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
