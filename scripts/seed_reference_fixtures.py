#!/usr/bin/env python3
"""Seed local (gitignored) data/reference fixtures for keystone-m3 tests.

This creates minimal, deterministic fixtures required by tests when the
data/ directory is not tracked. It does not overwrite existing files.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"
DATA = ROOT / "data"


def _write(path: Path, payload: object) -> bool:
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return True


def main() -> int:
    created = []

    rating_areas = {
        "RA1": {"label": "Northwest", "counties": ["Clarion", "Crawford", "Erie", "Forest", "McKean", "Mercer", "Venango", "Warren"], "major_systems": [{"name": "UPMC Northwest"}]},
        "RA2": {"label": "North Central", "counties": ["Cameron", "Elk", "Potter"], "major_systems": [{"name": "UPMC Cole"}]},
        "RA3": {"label": "Northeast", "counties": ["Bradford", "Carbon", "Clinton", "Lackawanna", "Luzerne", "Lycoming", "Monroe", "Pike", "Sullivan", "Susquehanna", "Tioga", "Wayne", "Wyoming"], "major_systems": [{"name": "Geisinger"}]},
        "RA4": {"label": "Southwest (Pittsburgh)", "counties": ["Allegheny", "Armstrong", "Beaver", "Butler", "Fayette", "Greene", "Indiana", "Lawrence", "Washington", "Westmoreland"], "major_systems": [{"name": "UPMC"}, {"name": "Allegheny Health Network"}]},
        "RA5": {"label": "South Central West", "counties": ["Bedford", "Blair", "Cambria", "Clearfield", "Huntingdon", "Jefferson", "Somerset"], "major_systems": [{"name": "Conemaugh"}]},
        "RA6": {"label": "Central / Lehigh Valley", "counties": ["Centre", "Columbia", "Lehigh", "Mifflin", "Montour", "Northampton", "Northumberland", "Schuylkill", "Snyder", "Union"], "major_systems": [{"name": "Lehigh Valley Health Network"}, {"name": "Geisinger"}]},
        "RA7": {"label": "South Central East", "counties": ["Adams", "Berks", "Lancaster", "York"], "major_systems": [{"name": "WellSpan"}, {"name": "Penn Medicine Lancaster General"}]},
        "RA8": {"label": "Southeast (Philadelphia)", "counties": ["Bucks", "Chester", "Delaware", "Montgomery", "Philadelphia"], "major_systems": [{"name": "Penn Medicine"}, {"name": "Jefferson Health"}]},
        "RA9": {"label": "Capital / Cumberland Valley", "counties": ["Cumberland", "Dauphin", "Franklin", "Fulton", "Juniata", "Lebanon", "Perry"], "major_systems": [{"name": "UPMC Central Pa"}, {"name": "Penn State Health"}]},
    }

    targets = [
        (REF / "pa_rating_areas_and_counties.json", {"rating_areas": rating_areas}),
        (REF / "mpfs_2026_common_cpt_benchmarks.json", {
            "year": 2026,
            "source": "CMS MPFS 2026 common CPT benchmarks (fixture)",
            "codes": {
                "99281": {"description": "ED visit level 1", "mpfs_usd": "22.44"},
                "99282": {"description": "ED visit level 2", "mpfs_usd": "44.61"},
                "99283": {"description": "ED visit level 3", "mpfs_usd": "74.30"},
                "99284": {"description": "ED visit level 4", "mpfs_usd": "124.50"},
                "99285": {"description": "ED visit level 5", "mpfs_usd": "182.04"},
                "99213": {"description": "Office visit established level 3", "mpfs_usd": "90.00"},
                "99214": {"description": "Office visit established level 4", "mpfs_usd": "126.00"},
            },
        }),
        (REF / "fpl_2026_guidelines.json", {
            "year": 2026,
            "source": "HHS Poverty Guidelines 2026 (fixture)",
            "base_household_1_usd": "15960.00",
            "per_additional_person_usd": "5680.00",
        }),
        (REF / "rating_areas_2026.json", {"year": 2026, "source": "PA DOI/PID geographic RA1-RA9 (fixture)", "rating_areas": rating_areas}),
        (REF / "rating_areas_2027.json", {"year": 2027, "source": "PA DOI/PID geographic RA1-RA9 (fixture)", "rating_areas": rating_areas}),
        (REF / "rating_area_drift_2026_2027_allowlist.json", {}),
        (DATA / "sample_blackbox_timeline.json", {
            "case_id": "BB-SAMPLE-001",
            "documents": [
                {"doc_id": "BILL-001", "doc_type": "bill", "event_date": "2026-09-01", "source": "hospital_portal", "stated_balance": "500.00", "summary": "Initial itemized bill", "citation": "Hospital statement 2026-09-01"},
                {"doc_id": "PAY-001", "doc_type": "payment_record", "event_date": "2026-09-10", "source": "patient_bank", "payment_amount": "100.00", "summary": "Patient payment posted", "citation": "Check #1001"},
                {"doc_id": "COL-001", "doc_type": "collection_notice", "event_date": "2026-09-20", "source": "collector_letter", "stated_balance": "500.00", "summary": "Collection notice demanding full balance despite payment", "citation": "Collection notice 2026-09-20"},
                {"doc_id": "ECA-001", "doc_type": "eca_notice", "event_date": "2026-10-01", "source": "hospital_billing", "stated_balance": "700.00", "summary": "Extraordinary collection action notice with inflated balance", "citation": "ECA notice 2026-10-01"},
            ],
        }),
    ]
    for path, payload in targets:
        if _write(path, payload):
            created.append(str(path.relative_to(ROOT)))

    print(f"created={len(created)}")
    for p in created:
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
