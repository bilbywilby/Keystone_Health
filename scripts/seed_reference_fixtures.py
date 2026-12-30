#!/usr/bin/env python3
"""Seed local (gitignored) data/reference fixtures for keystone-m3 tests.

Creates deterministic fixtures required by tests when data/ is not tracked.
Values are based on real public sources (noted per file). Does not overwrite.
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

    # Real 2026 CMS MPFS (RVU26A, non-QP CF $33.4009, 2026 GPCI).
    # Base amounts are non-facility for Rest of PA (locality 99: PW 1.000, PE 0.918, MP 0.945).
    # RA8 (Philadelphia locality 01: PW 1.018, PE 1.041, MP 1.193) differs for office visits.
    # Sources: https://www.cms.gov/medicare/payment/fee-schedules/physician/pfs-relative-value-files/rvu26a
    #          https://www.cms.gov/cciio/programs-and-initiatives/health-insurance-market-reforms/pa-gra
    rest_pa_nonfac = {
        "99212": "56.55", "99213": "91.03", "99214": "129.87", "99215": "184.47",
        "99281": "10.83", "99282": "39.75", "99283": "68.34", "99284": "116.36", "99285": "168.68",
    }
    philly_nonfac = {
        "99212": "61.66", "99213": "98.55", "99214": "140.40", "99215": "199.19",
        "99281": "11.43", "99282": "41.92", "99283": "72.11", "99284": "122.76", "99285": "177.74",
    }
    # RVU components from CMS RVU26A (Jan 2026 non-QPP). CF 2026 non-QP = 33.4009.
    rvu = {
        "99212": {"work_rvu": "0.70", "pe_rvu_nonfacility": "1.02", "pe_rvu_facility": "0.17", "mp_rvu": "0.06"},
        "99213": {"work_rvu": "1.30", "pe_rvu_nonfacility": "1.46", "pe_rvu_facility": "0.33", "mp_rvu": "0.09"},
        "99214": {"work_rvu": "1.92", "pe_rvu_nonfacility": "2.00", "pe_rvu_facility": "0.47", "mp_rvu": "0.14"},
        "99215": {"work_rvu": "2.80", "pe_rvu_nonfacility": "2.75", "pe_rvu_facility": "0.75", "mp_rvu": "0.21"},
        "99281": {"work_rvu": "0.25", "pe_rvu_nonfacility": "0.05", "pe_rvu_facility": "0.05", "mp_rvu": "0.03"},
        "99282": {"work_rvu": "0.93", "pe_rvu_nonfacility": "0.17", "pe_rvu_facility": "0.17", "mp_rvu": "0.11"},
        "99283": {"work_rvu": "1.60", "pe_rvu_nonfacility": "0.28", "pe_rvu_facility": "0.28", "mp_rvu": "0.20"},
        "99284": {"work_rvu": "2.74", "pe_rvu_nonfacility": "0.45", "pe_rvu_facility": "0.45", "mp_rvu": "0.35"},
        "99285": {"work_rvu": "4.00", "pe_rvu_nonfacility": "0.65", "pe_rvu_facility": "0.65", "mp_rvu": "0.48"},
    }
    codes = {
        "99212": {"description": "Office/outpatient visit est SF 10 min", "mpfs_usd": rest_pa_nonfac["99212"], "setting": "non_facility", **rvu["99212"]},
        "99213": {"description": "Office/outpatient visit est low 20 min", "mpfs_usd": rest_pa_nonfac["99213"], "setting": "non_facility", **rvu["99213"]},
        "99214": {"description": "Office/outpatient visit est mod 30 min", "mpfs_usd": rest_pa_nonfac["99214"], "setting": "non_facility", **rvu["99214"]},
        "99215": {"description": "Office/outpatient visit est high 40 min", "mpfs_usd": rest_pa_nonfac["99215"], "setting": "non_facility", **rvu["99215"]},
        "99281": {"description": "ED visit level 1 (may require physician/QHP)", "mpfs_usd": rest_pa_nonfac["99281"], "setting": "facility", **rvu["99281"]},
        "99282": {"description": "ED visit level 2 straightforward MDM", "mpfs_usd": rest_pa_nonfac["99282"], "setting": "facility", **rvu["99282"]},
        "99283": {"description": "ED visit level 3 low MDM", "mpfs_usd": rest_pa_nonfac["99283"], "setting": "facility", **rvu["99283"]},
        "99284": {"description": "ED visit level 4 moderate MDM", "mpfs_usd": rest_pa_nonfac["99284"], "setting": "facility", **rvu["99284"]},
        "99285": {"description": "ED visit level 5 high MDM", "mpfs_usd": rest_pa_nonfac["99285"], "setting": "facility", **rvu["99285"]},
    }

    targets = [
        (REF / "pa_rating_areas_and_counties.json", {
            "source": "CMS CCIIO Pennsylvania Geographic Rating Areas (PA-GRA), page last modified 2024-09-10",
            "source_url": "https://www.cms.gov/cciio/programs-and-initiatives/health-insurance-market-reforms/pa-gra",
            "rating_areas": rating_areas,
        }),
        (REF / "mpfs_2026_common_cpt_benchmarks.json", {
            "year": 2026,
            "source": "CMS RVU26A (2026) non-QP CF $33.4009; PA GPCI 2026 (localities 01/99)",
            "source_url": "https://www.cms.gov/medicare/payment/fee-schedules/physician/pfs-relative-value-files/rvu26a",
            "locality_note": "Base mpfs_usd is Rest of PA (locality 99, all counties except Bucks/Chester/Delaware/Montgomery/Philadelphia). RA8 uses Philadelphia locality 01.",
            "conversion_factor_non_qp": "33.4009",
            "codes": codes,
            "rating_area_benchmarks": {
                "2026": {
                    "RA8": {cpt: {"mpfs_usd": amt} for cpt, amt in philly_nonfac.items()},
                }
            },
        }),
        (REF / "gpci_by_rating_area.json", {
            "year": 2026,
            "source": "CMS GPCI2026.csv (RVU26A) + 26LOCCO.csv locality county mapping",
            "source_url": "https://www.cms.gov/medicare/payment/fee-schedules/physician/pfs-relative-value-files/rvu26a",
            "gpci": {
                "2026": {
                    "RA1": {"work": "1.000", "pe": "0.918", "mp": "0.945", "locality": "PA 99 Rest of Pennsylvania"},
                    "RA2": {"work": "1.000", "pe": "0.918", "mp": "0.945", "locality": "PA 99 Rest of Pennsylvania"},
                    "RA3": {"work": "1.000", "pe": "0.918", "mp": "0.945", "locality": "PA 99 Rest of Pennsylvania"},
                    "RA4": {"work": "1.000", "pe": "0.918", "mp": "0.945", "locality": "PA 99 Rest of Pennsylvania"},
                    "RA5": {"work": "1.000", "pe": "0.918", "mp": "0.945", "locality": "PA 99 Rest of Pennsylvania"},
                    "RA6": {"work": "1.000", "pe": "0.918", "mp": "0.945", "locality": "PA 99 Rest of Pennsylvania"},
                    "RA7": {"work": "1.000", "pe": "0.918", "mp": "0.945", "locality": "PA 99 Rest of Pennsylvania"},
                    "RA8": {"work": "1.018", "pe": "1.041", "mp": "1.193", "locality": "PA 01 Metropolitan Philadelphia (Bucks,Chester,Delaware,Montgomery,Philadelphia)"},
                    "RA9": {"work": "1.000", "pe": "0.918", "mp": "0.945", "locality": "PA 99 Rest of Pennsylvania"},
                }
            },
        }),
        (REF / "fpl_2026_guidelines.json", {
            "year": 2026,
            "source": "HHS/ASPE 2026 Poverty Guidelines (48 contiguous states + DC)",
            "source_url": "https://aspe.hhs.gov/topics/poverty-economic-mobility/poverty-guidelines",
            "published": "2026-01-15 Federal Register 2026-00755",
            "base_household_1_usd": "15960.00",
            "per_additional_person_usd": "5680.00",
        }),
        (REF / "rating_areas_2026.json", {"year": 2026, "source": "CMS CCIIO PA-GRA geographic RA1-RA9 (67 counties)", "source_url": "https://www.cms.gov/cciio/programs-and-initiatives/health-insurance-market-reforms/pa-gra", "rating_areas": rating_areas}),
        (REF / "rating_areas_2027.json", {"year": 2027, "source": "CMS CCIIO PA-GRA geographic RA1-RA9 (67 counties); 2027 carrier footprints not overlaid", "source_url": "https://www.cms.gov/cciio/programs-and-initiatives/health-insurance-market-reforms/pa-gra", "rating_areas": rating_areas}),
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
