#!/usr/bin/env python3
"""Validate bundled PA/CMS reference fixtures before app or test use.

This tool deliberately fails closed when required datasets are missing or
structurally invalid. It is offline-only and uses only Python stdlib.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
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

    lock_path = ROOT / "REFERENCE_LOCK.sha256"
    if not lock_path.is_file() or lock_path.is_symlink():
        return fail("missing or unsafe REFERENCE_LOCK.sha256")

    try:
        lock_lines = lock_path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return fail("REFERENCE_LOCK.sha256 is not UTF-8")

    lock: dict[str, str] = {}
    for line in lock_lines:
        if not line.strip():
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            return fail("malformed REFERENCE_LOCK.sha256 line")
        digest, name = parts
        normalized_name = name.removeprefix("data/reference/")
        lock[normalized_name] = digest.lower()

    if set(lock) != set(REQUIRED):
        return fail("REFERENCE_LOCK.sha256 does not exactly cover required fixtures")

    loaded: dict[str, object] = {}
    for name in REQUIRED:
        path = REF / name
        if path.is_symlink():
            return fail(f"refusing symlink fixture: {name}")
        if not path.is_file():
            return fail(f"missing required fixture: {name}")

        try:
            st = path.lstat()
        except OSError as exc:
            return fail(f"cannot lstat fixture {name}: {exc}")
        if not stat.S_ISREG(st.st_mode):
            return fail(f"fixture is not regular: {name}")

        try:
            data = path.read_bytes()
        except OSError as exc:
            return fail(f"cannot read fixture {name}: {exc}")
        actual = hashlib.sha256(data).hexdigest()
        expected = lock.get(name)
        if actual != expected:
            return fail(f"SHA-256 drift for {name}: expected {expected}, got {actual}")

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

    # Regulatory fixtures must carry explicit effective-date and plan-year metadata.
    for name in ("carc_rarc_reference.json", "pa_regulatory_resources.json", "mpfs_2026_common_cpt_benchmarks.json", "pa_rating_areas_and_counties.json"):
        payload = loaded[name]
        if not isinstance(payload, dict):
            return fail(f"{name} must be an object")
        if payload.get("schema_version") != "1.0":
            return fail(f"{name} has missing or unsupported schema_version")
        if not isinstance(payload.get("effective_date"), str) or len(payload["effective_date"]) < 10:
            return fail(f"{name} lacks effective_date")
        if payload.get("plan_year") not in (2026, 2027):
            return fail(f"{name} has missing or unsupported plan_year")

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
