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
    codes = {}
    desc = {
        "99212": ("Office/outpatient visit est SF 10 min", "non_facility"),
        "99213": ("Office/outpatient visit est low 20 min", "non_facility"),
        "99214": ("Office/outpatient visit est mod 30 min", "non_facility"),
        "99215": ("Office/outpatient visit est high 40 min", "non_facility"),
        "99281": ("ED visit level 1 (may require physician/QHP)", "facility"),
        "99282": ("ED visit level 2 straightforward MDM", "facility"),
        "99283": ("ED visit level 3 low MDM", "facility"),
        "99284": ("ED visit level 4 moderate MDM", "facility"),
        "99285": ("ED visit level 5 high MDM", "facility"),
    }
    for cpt in ["99212","99213","99214","99215","99281","99282","99283","99284","99285"]:
        d, setting = desc[cpt]
        e = dict(rvu[cpt])
        # backward/forward-compatible PE aliases
        e["pe_rvu"] = e["pe_rvu_nonfacility"]
        e["non_facility_pe_rvu"] = e["pe_rvu_nonfacility"]
        e["facility_pe_rvu"] = e["pe_rvu_facility"]
        codes[cpt] = {
            "description": d,
            "mpfs_usd": rest_pa_nonfac[cpt],
            "setting": setting,
            **e,
        }

    targets = [
        (REF / "pa_rating_areas_and_counties.json", {
            "schema_version": "1.0",
            "effective_date": "2026-01-01",
            "plan_year": 2026,
            "source": "CMS CCIIO Pennsylvania Geographic Rating Areas (PA-GRA), page last modified 2024-09-10",
            "source_url": "https://www.cms.gov/cciio/programs-and-initiatives/health-insurance-market-reforms/pa-gra",
            "rating_areas": rating_areas,
        }),
        (REF / "mpfs_2026_common_cpt_benchmarks.json", {
            "schema_version": "1.0",
            "effective_date": "2026-01-01",
            "plan_year": 2026,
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
        (REF / "carc_rarc_reference.json", {'carc_codes': {'CO-11': {'guidance': 'Verify ICD-10 vs CPT linkage and request medical record '
                                      'review.',
                          'label': 'The diagnosis is inconsistent with the procedure',
                          'pa_hook': 'Often masks medical-necessity denials as coding errors.',
                          'strategic_risk': 'high_if_n130'},
                'CO-16': {'guidance': 'Demand exact missing documentation item; if paired with '
                                      'N130, flag strategic coding.',
                          'label': 'Claim/service lacks information or has submission/billing '
                                   'error(s)',
                          'pa_hook': 'CMS MLN MM6229 requires an accompanying RARC specifying what '
                                     'information is missing.',
                          'strategic_risk': 'medium_if_n130'},
                'CO-45': {'guidance': 'Ensure CO-45 write-off was subtracted from patient balance.',
                          'label': 'Charge exceeds fee schedule/maximum allowable or '
                                   'contracted/legislated fee arrangement',
                          'pa_hook': 'Contractual write-off — provider generally cannot balance '
                                     'bill patient for CO-45.',
                          'strategic_risk': 'low_contractual_writeoff'},
                'CO-50': {'guidance': 'Check RARC; if N130 or no clinical policy cited, challenge '
                                      'via Template E / PA IRO.',
                          'label': "Non-covered services (not deemed a 'medical necessity' by the "
                                   'payer)',
                          'pa_hook': 'PA Act 68 of 1998 (40 P.S. § 991.2101 et seq.) requires '
                                     'clinical criteria based on accepted medical standards.',
                          'strategic_risk': 'high_if_n130'},
                'CO-96': {'guidance': 'Request specific plan exclusion citation under ERISA § 503 '
                                      '/ PA Act 68.',
                          'label': 'Non-covered charge(s)',
                          'pa_hook': 'Catch-all exclusion code; verify exact plan exclusion '
                                     'clause.',
                          'strategic_risk': 'medium'},
                'CO-99': {'guidance': 'High-priority challenge for specificity; include in '
                                      'crowdsourced TiC telemetry.',
                          'label': 'Generic/Other adjustment (vague catch-all)',
                          'pa_hook': 'Lacks specific clinical or contractual justification.',
                          'strategic_risk': 'critical'},
                'OA-99': {'guidance': 'Flagged automatically by strategic_score() (+3) for appeal '
                                      'and telemetry.',
                          'label': 'Other Adjustment (unexplained generic catch-all)',
                          'pa_hook': 'No defined clinical meaning; masks denial specificity.',
                          'strategic_risk': 'critical'},
                'PR-1': {'guidance': 'Confirm provider is in-network or NSA-capped.',
                         'label': 'Deductible Amount',
                         'pa_hook': 'Verify against EOB deductible accumulator and NSA in-network '
                                    'cap.',
                         'strategic_risk': 'low_cost_share'},
                'PR-2': {'guidance': 'Confirm contractual write-off applied before coinsurance '
                                     'calculation.',
                         'label': 'Coinsurance Amount',
                         'pa_hook': 'Verify coinsurance % against allowed/QPA amount.',
                         'strategic_risk': 'low_cost_share'},
                'PR-204': {'guidance': 'Verify whether a signed Advance Beneficiary Notice (ABN) '
                                       'is on file.',
                           'label': 'This service/equipment/drug is not covered under the '
                                    "patient's current benefit plan",
                           'pa_hook': 'Shifting liability to patient without prior signed ABN or '
                                      'valid NSA waiver may be invalid.',
                           'strategic_risk': 'high_without_abn'},
                'PR-3': {'guidance': 'Check for duplicate facility/professional copays.',
                         'label': 'Co-payment Amount',
                         'pa_hook': 'Standard copay; verify single copay per encounter.',
                         'strategic_risk': 'low_cost_share'}},
 'rarc_codes': {'N115': {'label': 'This decision was based on a Local Coverage Determination '
                                  '(LCD).',
                         'notes': 'Cites an LCD policy; verify exact LCD criterion.',
                         'specificity': 'specific'},
                'N130': {'label': 'Consult plan benefit documents/guidelines for information about '
                                  'restrictions for this service.',
                         'notes': 'Generic pointer lacking specific clinical criteria; triggers '
                                  'strategic_score() and Act 68 challenge when paired with CO-50.',
                         'specificity': 'generic'},
                'N386': {'label': 'This decision was based on a National Coverage Determination '
                                  '(NCD).',
                         'notes': 'Cites an NCD; verify clinical criteria.',
                         'specificity': 'specific'}}}),
        (REF / "pa_regulatory_resources.json", {'federal_resources': [{'name': 'CMS No Surprises Help Desk',
                        'phone': '1-800-985-3059',
                        'purpose': 'Report prohibited out-of-network balance billing (emergency, '
                                   'ancillary at in-network facility, air ambulance) or missing '
                                   'QPA disclosures.',
                        'statute': '42 U.S.C. § 300gg-111; 45 C.F.R. § 149',
                        'url': 'https://www.cms.gov/nosurprises'},
                       {'name': 'Consumer Financial Protection Bureau (CFPB) — Debt Collection '
                                'Complaints',
                        'purpose': 'Report FDCPA / Regulation F violations (missing 5-day '
                                   'validation notice, continued collection during 30-day dispute, '
                                   'time-barred suit threats).',
                        'statute': '15 U.S.C. § 1692g, § 1692e; 12 C.F.R. § 1006.26(b)',
                        'url': 'https://www.consumerfinance.gov/complaint/'},
                       {'name': 'IRS Tax-Exempt Hospital 501(r) Compliance (Form 990 / FAP)',
                        'purpose': 'Verify 501(c)(3) hospital Financial Assistance Policy (FAP), '
                                   '120-day ECA moratorium, 240-day FAP window, and AGB '
                                   'limitation.',
                        'statute': '26 U.S.C. § 501(r); 26 C.F.R. § 1.501(r)-6',
                        'url': 'https://www.irs.gov/charities-non-profits/charitable-organizations/requirements-for-501c3-hospitals-under-the-affordable-care-act-section-501r'},
                       {'name': 'U.S. Department of Labor EBSA (Self-Funded ERISA Plans)',
                        'purpose': 'Request free claim file / internal clinical criteria or file '
                                   'complaint for self-funded employer ERISA health plans.',
                        'statute': '29 U.S.C. § 1133; 29 C.F.R. § 2560.503-1',
                        'url': 'https://www.askebsa.dol.gov/'}],
 'pennsylvania_resources': [{'name': 'Pennsylvania Insurance Department (PID) — External Review '
                                     '(IRO)',
                             'purpose': 'File binding state-run Independent Review Organization '
                                        '(IRO) appeal within 4 months of final adverse '
                                        'determination (fully-insured & Pennie plans).',
                             'statute': '40 P.S. § 991.2101 et seq. (PA Act 68)',
                             'url': 'https://www.pa.gov/reviewmyclaim'},
                            {'name': 'Pennsylvania Insurance Department — Consumer Services '
                                     'Complaint',
                             'purpose': 'Report insurer unfair claims practices, missing denial '
                                        'criteria, or No Surprises Act state-regulated violations.',
                             'statute': '40 P.S. § 1171.5 (Unfair Insurance Practices Act)',
                             'url': 'https://www.pa.gov/agencies/insurance/consumer-resources/file-a-complaint'},
                            {'name': 'Pennsylvania Attorney General — Bureau of Consumer '
                                     'Protection',
                             'purpose': 'Report first-party hospital or third-party collector '
                                        'FCEUA violations, threats of arrest, or unlawful wage '
                                        'garnishment threats.',
                             'statute': '73 P.S. § 2270.4 (FCEUA); 42 Pa.C.S. § 8127',
                             'url': 'https://www.attorneygeneral.gov/submit-a-complaint/'},
                            {'name': 'PA Legal Aid Network (PLAN)',
                             'purpose': 'Locate free/low-cost civil legal aid in Pennsylvania for '
                                        'time-barred medical debt lawsuits or hospital collection '
                                        'defense.',
                             'statute': '42 Pa.C.S. § 5525(a)',
                             'url': 'https://palegalaid.net/'}]}),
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
        if path.name in ("carc_rarc_reference.json", "pa_regulatory_resources.json", "pa_rating_areas_and_counties.json", "mpfs_2026_common_cpt_benchmarks.json"):
            if isinstance(payload, dict):
                payload.setdefault("schema_version", "1.0")
                payload.setdefault("effective_date", "2026-01-01")
                payload.setdefault("plan_year", 2026)
        if _write(path, payload):
            created.append(str(path.relative_to(ROOT)))

    print(f"created={len(created)}")
    for p in created:
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
