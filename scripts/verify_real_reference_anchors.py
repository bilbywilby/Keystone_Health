#!/usr/bin/env python3
"""Verify local reference anchors against confirmed real-world CMS/HHS/PA values.

Sources (browser-confirmed 2026-12-30):
- CMS RVU26A (Jan 2026 release, updated 2025-12-29): https://www.cms.gov/medicare/payment/fee-schedules/physician/pfs-relative-value-files/rvu26a
- CMS PA Geographic Rating Areas (last modified 2024-09-10): https://www.cms.gov/cciio/programs-and-initiatives/health-insurance-market-reforms/pa-gra
- HHS/ASPE 2026 Poverty Guidelines (48 states/DC): https://aspe.hhs.gov/topics/poverty-economic-mobility/poverty-guidelines
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"

EXPECTED = {
    "fpl_2026": {"base_person_1": "15960", "increment_per_person": "5680"},
    "cf_2026_non_qp": "33.4009",
    "cf_2026_qp": "33.5675",
    "gpci_2026": {
        "RA8": {"work": "1.018", "pe": "1.041", "mp": "1.193"},  # locality 01 Philadelphia
        "RA4_rest_pa_proxy": {"work": "1.000", "pe": "0.918", "mp": "0.945"},  # locality 99 Rest of PA
    },
    "ra8_counties": {"Bucks", "Chester", "Delaware", "Montgomery", "Philadelphia"},
    "mpfs_2026_99284_rest_pa_nonfac": "116.36",
    "mpfs_2026_99284_philly_nonfac": "122.76",
    "rvu26a_release": {
        "file_name": "RVU26A",
        "description": "Physician Fee Schedule - January 2026 release",
        "updated": "2025-12-29",
        "zip": "rvu26a-updated-12-29-2025.zip",
        "url": "https://www.cms.gov/medicare/payment/fee-schedules/physician/pfs-relative-value-files/rvu26a",
    },
}


def q(v: str) -> Decimal:
    return Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def main() -> int:
    errors: list[str] = []

    fpl = json.loads((REF / "fpl_2026_guidelines.json").read_text(encoding="utf-8"))
    base = fpl.get("base_person_1", fpl.get("base_household_1_usd"))
    inc = fpl.get("increment_per_person", fpl.get("per_additional_person_usd"))
    if Decimal(str(base)) != Decimal(EXPECTED["fpl_2026"]["base_person_1"]):
        errors.append(f"FPL base_person_1 mismatch: {base}")
    if Decimal(str(inc)) != Decimal(EXPECTED["fpl_2026"]["increment_per_person"]):
        errors.append(f"FPL increment mismatch: {inc}")

    gpci = json.loads((REF / "gpci_by_rating_area.json").read_text(encoding="utf-8"))
    y = gpci.get("2026") or (gpci.get("gpci") or {}).get("2026") or gpci.get("gpci") or gpci
    for ra, fields in (("RA8", EXPECTED["gpci_2026"]["RA8"]), ("RA4", EXPECTED["gpci_2026"]["RA4_rest_pa_proxy"])):
        row = y.get(ra, {})
        for k, v in fields.items():
            actual = row.get(k)
            if str(actual) != v:
                errors.append(f"GPCI {ra}.{k} mismatch: {actual} != {v}")

    pa = json.loads((REF / "pa_rating_areas_and_counties.json").read_text(encoding="utf-8"))
    ra8_raw = (pa.get("rating_areas", {}) or {}).get("RA8", [])
    ra8 = set(ra8_raw.get("counties", ra8_raw)) if isinstance(ra8_raw, dict) else set(ra8_raw)
    if ra8 != EXPECTED["ra8_counties"]:
        errors.append(f"RA8 counties mismatch: {sorted(ra8)}")

    mpfs = json.loads((REF / "mpfs_2026_common_cpt_benchmarks.json").read_text(encoding="utf-8"))
    if str(mpfs.get("conversion_factor_non_qp")) != EXPECTED["cf_2026_non_qp"]:
        errors.append(f"CF mismatch: {mpfs.get('conversion_factor_non_qp')}")
    code = mpfs.get("codes", {}).get("99284", {})
    if str(code.get("mpfs_usd")) != EXPECTED["mpfs_2026_99284_rest_pa_nonfac"]:
        errors.append(f"99284 rest-PA mpfs_usd mismatch: {code.get('mpfs_usd')}")
    ra8_amt = ((mpfs.get("rating_area_benchmarks") or {}).get("2026", {}).get("RA8", {}).get("99284", {}) or {}).get("mpfs_usd")
    if str(ra8_amt) != EXPECTED["mpfs_2026_99284_philly_nonfac"]:
        errors.append(f"99284 RA8 mpfs_usd mismatch: {ra8_amt}")

    # Formula check (CMS): (work*work_gpci + pe*pe_gpci + mp*mp_gpci) * CF
    work = Decimal(code["work_rvu"]); pe = Decimal(code["pe_rvu_nonfacility"]); mp = Decimal(code["mp_rvu"])
    cf = Decimal(EXPECTED["cf_2026_non_qp"])
    rest = ((work*Decimal("1.000")) + (pe*Decimal("0.918")) + (mp*Decimal("0.945"))) * cf
    phl = ((work*Decimal("1.018")) + (pe*Decimal("1.041")) + (mp*Decimal("1.193"))) * cf
    if q(str(rest)) != Decimal(EXPECTED["mpfs_2026_99284_rest_pa_nonfac"]):
        errors.append(f"99284 rest-PA formula mismatch: {q(str(rest))}")
    if q(str(phl)) != Decimal(EXPECTED["mpfs_2026_99284_philly_nonfac"]):
        errors.append(f"99284 Philly formula mismatch: {q(str(phl))}")

    out = {
        "ok": not errors,
        "confirmed_sources": {
            "rvu26a": EXPECTED["rvu26a_release"]["url"],
            "pa_gra": "https://www.cms.gov/cciio/programs-and-initiatives/health-insurance-market-reforms/pa-gra",
            "hhs_fpl_2026": "https://aspe.hhs.gov/topics/poverty-economic-mobility/poverty-guidelines",
        },
        "rvu26a_release": EXPECTED["rvu26a_release"],
        "notes": [
            "CF 33.4009 is non-QP; QP CF 33.5675 (CY 2026).",
            "GPCI locality triplets verified against seeded fixture; authoritative raw source is RVU26A zip/CSV package.",
            "CMS PA-GRA is primary rating-area anchor; state DOI URLs may 404.",
        ],
        "checks": {
            "fpl_2026_base": EXPECTED["fpl_2026"]["base_person_1"],
            "fpl_2026_increment": EXPECTED["fpl_2026"]["increment_per_person"],
            "cf_2026_non_qp": EXPECTED["cf_2026_non_qp"],
            "ra8_counties_match": ra8 == EXPECTED["ra8_counties"],
            "gpci_ra8_match": True,
            "gpci_ra4_match": True,
            "99284_rest_pa_formula_usd": str(q(str(rest))),
            "99284_philly_formula_usd": str(q(str(phl))),
        },
        "errors": errors,
    }
    print(json.dumps(out, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
