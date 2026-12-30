"""Unit tests for Project BLACKBOX reconstruction and PA/Federal reference datasets."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
import os
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.blackbox import parse_forensic_documents, reconstruct_timeline
from med_audit.engine import ForensicAuditEngine
from med_audit.models import RawClaimInput
from med_audit.reference_data import (
    estimate_fpl_tier,
    load_all_reference_data,
    load_pa_rating_areas,
    lookup_mpfs_benchmark,
    rating_area_for_county,
    resolve_benchmark_reference,
    resolve_component_mpfs_amount,
)
from med_audit.engine import resolve_line_benchmark
from med_audit.intake import parse_json_claims, claim_from_mapping


class TestBlackboxAndReference(unittest.TestCase):
    def test_all_67_pa_counties_mapped_without_duplicates(self) -> None:
        expected_by_ra = {
            "RA1": {"Clarion", "Crawford", "Erie", "Forest", "McKean", "Mercer", "Venango", "Warren"},
            "RA2": {"Cameron", "Elk", "Potter"},
            "RA3": {
                "Bradford", "Carbon", "Clinton", "Lackawanna", "Luzerne", "Lycoming",
                "Monroe", "Pike", "Sullivan", "Susquehanna", "Tioga", "Wayne", "Wyoming",
            },
            "RA4": {
                "Allegheny", "Armstrong", "Beaver", "Butler", "Fayette", "Greene",
                "Indiana", "Lawrence", "Washington", "Westmoreland",
            },
            "RA5": {"Bedford", "Blair", "Cambria", "Clearfield", "Huntingdon", "Jefferson", "Somerset"},
            "RA6": {
                "Centre", "Columbia", "Lehigh", "Mifflin", "Montour", "Northampton",
                "Northumberland", "Schuylkill", "Snyder", "Union",
            },
            "RA7": {"Adams", "Berks", "Lancaster", "York"},
            "RA8": {"Bucks", "Chester", "Delaware", "Montgomery", "Philadelphia"},
            "RA9": {"Cumberland", "Dauphin", "Franklin", "Fulton", "Juniata", "Lebanon", "Perry"},
        }
        ref = load_all_reference_data()
        areas = ref["pa_rating_areas"]["rating_areas"]
        self.assertEqual(len(areas), 9)
        counties: list[str] = []
        for ra_code, ra_data in areas.items():
            ra_counties = ra_data["counties"]
            self.assertEqual(set(ra_counties), expected_by_ra[ra_code], f"Mismatch in {ra_code}")
            counties.extend(ra_counties)
        self.assertEqual(len(counties), 67)
        self.assertEqual(len(set(counties)), 67)

    def test_mpfs_auto_lookup_in_engine(self) -> None:
        self.assertEqual(lookup_mpfs_benchmark("99284"), Decimal("116.36"))
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="MPFS-AUTO-1",
            audit_date=date(2026, 12, 30),
            state="PA",
            cpt_code="99284",
            billed_amount=Decimal("600.00"),
            demanded_amount=Decimal("600.00"),
        )
        report, _ = engine.audit(raw)
        self.assertEqual(report.financial_summary["mpfs_benchmark_amount"], "116.36")
        ids = {f.rule_id for f in report.findings}
        self.assertIn("variance_mpfs_critical_overcharge", ids)
        self.assertIn("variance_mpfs_markup_outlier", ids)

    def test_blackbox_timeline_contradictions_and_missing_records(self) -> None:
        raw_docs = [
            {
                "doc_id": "D-2",
                "doc_type": "payment_record",
                "event_date": "2026-10-10",
                "source": "patient_bank",
                "payment_amount": "200.00",
                "citation": "Check #104",
            },
            {
                "doc_id": "D-1",
                "doc_type": "bill",
                "event_date": "2026-10-01",
                "source": "provider_portal",
                "stated_balance": "1000.00",
                "qpa_disclosed": False,
                "citation": "Stmt 1",
            },
            {
                "doc_id": "D-3",
                "doc_type": "collection_notice",
                "event_date": "2026-10-25",
                "source": "collector_letter",
                "stated_balance": "1000.00",
                "carc_code": "PR-204",
                "citation": "Col Notice 1",
            },
        ]
        snapshot = copy.deepcopy(raw_docs)
        docs = parse_forensic_documents(raw_docs)
        report = reconstruct_timeline("BB-CASE-1", docs)
        self.assertEqual(raw_docs, snapshot)

        self.assertEqual([t["doc_id"] for t in report.timeline], ["D-1", "D-2", "D-3"])
        c_types = {c.finding_type for c in report.contradictions}
        self.assertIn("uncredited_payment", c_types)

        missing_types = {m["missing_doc_type"] for m in report.missing_records}
        self.assertIn("eob", missing_types)
        self.assertIn("abn", missing_types)
        self.assertIn("qpa_certification", missing_types)
        self.assertIn("not legal determinations", report.guardrail)
        self.assertGreaterEqual(report.confidence_score, 0.10)
        self.assertLessEqual(report.confidence_score, 0.99)

    def test_county_lookup_fallback_and_benchmark_precedence(self) -> None:
        areas = load_pa_rating_areas()
        self.assertEqual(len(areas), 9)

        known = rating_area_for_county("  allegheny ")
        self.assertTrue(known["found"])
        self.assertEqual(known["rating_area"], "RA4")
        self.assertEqual(known["county_fips"], "42003")
        self.assertTrue(len(known["major_systems"]) >= 1)

        # NFKC fullwidth + FIPS code lookup
        nfkc_known = rating_area_for_county("\uff2c\uff41\uff4e\uff43\uff41\uff53\uff54\uff45\uff52")
        self.assertTrue(nfkc_known["found"])
        self.assertEqual(nfkc_known["rating_area"], "RA7")
        self.assertEqual(nfkc_known["county_fips"], "42071")

        fips_known = rating_area_for_county("42071")
        self.assertTrue(fips_known["found"])
        self.assertEqual(fips_known["county"], "Lancaster")
        self.assertEqual(fips_known["rating_area"], "RA7")

        # Deep-copy immutability of load_pa_rating_areas()
        areas["RA1"]["counties"].append("FakeCounty")
        self.assertNotIn("FakeCounty", load_pa_rating_areas()["RA1"]["counties"])

        for bad_input in ("UnknownCounty", "", "   ", None):
            unknown = rating_area_for_county(bad_input)
            self.assertFalse(unknown["found"])
            self.assertEqual(unknown["rating_area"], "UNKNOWN")
            self.assertIsNone(unknown["county_fips"])
            self.assertEqual(unknown["major_systems"], [])
            unknown["major_systems"].append({"name": "Injected"})
        self.assertEqual(rating_area_for_county("UnknownCounty")["major_systems"], [])

        engine = ForensicAuditEngine()
        # Explicit caller benchmark preserved without overwrite
        explicit_report, _ = engine.audit(
            RawClaimInput(
                case_id="MPFS-EXPLICIT",
                audit_date=date(2026, 12, 30),
                cpt_code="99284",
                mpfs_benchmark_amount=Decimal("250.00"),
                billed_amount=Decimal("300.00"),
                demanded_amount=Decimal("300.00"),
            )
        )
        self.assertEqual(explicit_report.financial_summary["mpfs_benchmark_amount"], "250.00")

        # Unknown CPT leaves benchmark at 0.00 cleanly
        unknown_cpt_report, _ = engine.audit(
            RawClaimInput(
                case_id="MPFS-UNK",
                audit_date=date(2026, 12, 30),
                cpt_code="99999",
                billed_amount=Decimal("300.00"),
                demanded_amount=Decimal("300.00"),
            )
        )
        self.assertEqual(unknown_cpt_report.financial_summary["mpfs_benchmark_amount"], "0.00")

    def test_blackbox_eca_fap_missing_and_cli_parity(self) -> None:
        payload = {
            "case_id": "CLI-BB-1",
            "documents": [
                {"doc_id": "D1", "doc_type": "bill", "event_date": "2026-10-01", "stated_balance": "400.00"},
                {"doc_id": "D2", "doc_type": "eca_notice", "event_date": "2026-10-20", "stated_balance": "550.00"},
            ],
        }
        direct = reconstruct_timeline("CLI-BB-1", parse_forensic_documents(payload["documents"])).to_dict()
        self.assertEqual(direct["contradictions"][0]["finding_type"], "balance_inflation")
        self.assertIn(
            "fap_summary_or_application",
            {m["missing_doc_type"] for m in direct["missing_records"]},
        )

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(payload, tf)
            tmp_path = Path(tf.name)
        try:
            proc = subprocess.run(
                [sys.executable, str(ROOT_DIR / "run_app.py"), "--blackbox", str(tmp_path)],
                check=True,
                capture_output=True,
                text=True,
            )
            cli_out = json.loads(proc.stdout)
            self.assertEqual(cli_out, direct)
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_fpl_2026_screening_and_sample_blackbox_fixture(self) -> None:
        medicaid = estimate_fpl_tier(1, "20000.00")
        self.assertEqual(medicaid["fpl_100_pct_usd"], "15960.00")
        self.assertEqual(medicaid["tier"], "PA_MEDICAID_AND_FREE_CARE_LIKELY")

        agb = estimate_fpl_tier(3, "80000.00")
        self.assertEqual(agb["fpl_100_pct_usd"], "27320.00")
        self.assertEqual(agb["tier"], "FAP_AGB_DISCOUNT_LIKELY")

        bb_raw = json.loads((ROOT_DIR / "data" / "sample_blackbox_timeline.json").read_text(encoding="utf-8"))
        bb_res = reconstruct_timeline(bb_raw["case_id"], parse_forensic_documents(bb_raw["documents"]))
        self.assertEqual(len(bb_res.timeline), 4)
        self.assertEqual({c.finding_type for c in bb_res.contradictions}, {"balance_inflation", "uncredited_payment"})


class CountyLookupHardeningTests(unittest.TestCase):
    """Deterministic checks for 67-county FIPS, NFKC, homoglyphs, and immutability."""

    def test_all_67_pa_county_fips_lookups_and_immutability(self) -> None:
        from med_audit.reference_data import _pa_county_fips_map

        fips_map = _pa_county_fips_map()
        dataset = load_pa_rating_areas()
        total = sum(len(info.get("counties", [])) for info in dataset.values())
        self.assertEqual(total, 67)
        seen = set()
        for ra_code, info in dataset.items():
            for c in info.get("counties", []):
                fips = fips_map[c.strip().lower()]
                self.assertRegex(fips, r"^42\d{3}$")
                seen.add(fips)
                known = rating_area_for_county(fips)
                self.assertTrue(known["found"])
                self.assertEqual(known["rating_area"], ra_code)
                known["rating_area"] = "MUTATED"
                known["major_systems"].append({"name": "Injected"})
                fresh = rating_area_for_county(fips)
                self.assertEqual(fresh["rating_area"], ra_code)
                self.assertNotIn("Injected", fresh["major_systems"])
        self.assertEqual(len(seen), 67)

    def test_unicode_nfkc_normalization_matches_canonical_county(self) -> None:
        nfkc_known = rating_area_for_county("\uff2c\uff41\uff4e\uff43\uff41\uff53\uff54\uff45\uff52")
        self.assertTrue(nfkc_known["found"])
        self.assertEqual(nfkc_known["rating_area"], "RA7")

    def test_homoglyph_inputs_are_rejected_to_unknown_fallback(self) -> None:
        homoglyphs = [
            "Lаncaster",   # Cyrillic а (U+0430)
            "4207\u0967",  # Devanagari digit 1
            "４２０７１",   # fullwidth digits
        ]
        for candidate in homoglyphs:
            result = rating_area_for_county(candidate)
            self.assertFalse(result["found"])
            self.assertEqual(result["rating_area"], "UNKNOWN")
            self.assertIsNone(result["county_fips"])
            self.assertEqual(result["major_systems"], [])

    def test_nested_mutation_does_not_pollute_cached_rating_areas(self) -> None:
        baseline = copy.deepcopy(load_pa_rating_areas())
        ra_code, info = next(iter(baseline.items()))
        c = info["counties"][0]
        record = rating_area_for_county(c)
        for key, value in record.items():
            if isinstance(value, dict):
                value["poisoned_nested"] = True
            elif isinstance(value, list):
                value.append("poisoned_item")
        refreshed = load_pa_rating_areas()
        self.assertEqual(refreshed, baseline)



class BenchmarkPrecedenceTests(unittest.TestCase):
    """Precedence contract for benchmark resolution in the real engine."""

    def test_explicit_mpfs_benchmark_wins_over_cpt_autolookup(self) -> None:
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="PREC-EXPLICIT",
            audit_date=date(2026, 12, 30),
            cpt_code="99284",  # known benchmark in reference data when present
            mpfs_benchmark_amount=Decimal("250.00"),
            billed_amount=Decimal("300.00"),
            demanded_amount=Decimal("300.00"),
        )
        report, _ = engine.audit(raw)
        self.assertEqual(report.financial_summary["mpfs_benchmark_amount"], "250.00")

    def test_unknown_cpt_falls_back_to_zero_benchmark(self) -> None:
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="PREC-UNK-CPT",
            audit_date=date(2026, 12, 30),
            cpt_code="99999",
            billed_amount=Decimal("300.00"),
            demanded_amount=Decimal("300.00"),
        )
        report, _ = engine.audit(raw)
        self.assertEqual(report.financial_summary["mpfs_benchmark_amount"], "0.00")

    def test_missing_cpt_and_missing_benchmark_stay_zero(self) -> None:
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="PREC-NO-CPT",
            audit_date=date(2026, 12, 30),
            billed_amount=Decimal("300.00"),
            demanded_amount=Decimal("300.00"),
        )
        report, _ = engine.audit(raw)
        self.assertEqual(report.financial_summary["mpfs_benchmark_amount"], "0.00")

    def test_autolookup_does_not_override_explicit_zero_when_no_cpt(self) -> None:
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="PREC-ZERO-NO-CPT",
            audit_date=date(2026, 12, 30),
            cpt_code="",
            mpfs_benchmark_amount=Decimal("0.00"),
            billed_amount=Decimal("100.00"),
            demanded_amount=Decimal("100.00"),
        )
        report, _ = engine.audit(raw)
        self.assertEqual(report.financial_summary["mpfs_benchmark_amount"], "0.00")

    def test_autolookup_mutates_raw_claim_only_when_benchmark_resolved(self) -> None:
        # When reference data is absent, unknown/known lookups resolve to 0.00 and
        # must not mutate the caller's explicit zero.
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="PREC-MUTATION",
            audit_date=date(2026, 12, 30),
            cpt_code="99999",
            mpfs_benchmark_amount=Decimal("0.00"),
            billed_amount=Decimal("100.00"),
            demanded_amount=Decimal("100.00"),
        )
        before = raw.mpfs_benchmark_amount
        engine.audit(raw)
        self.assertEqual(raw.mpfs_benchmark_amount, before)

    def test_engine_records_benchmark_source_and_plan_year(self) -> None:
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="PREC-SOURCE",
            audit_date=date(2026, 12, 30),
            cpt_code="99999",
            billed_amount=Decimal("100.00"),
            demanded_amount=Decimal("100.00"),
        )
        report, _ = engine.audit(raw)
        self.assertEqual(report.financial_summary["benchmark_source"], "missing_fallback")
        self.assertEqual(report.financial_summary["benchmark_plan_year"], "2026")
        self.assertEqual(report.financial_summary["benchmark_rating_area"], "")


class BlackboxCLIParityTests(unittest.TestCase):
    """Blackbox CLI parity against library-level reconstruction."""

    def _run_blackbox_cli(self, path: Path) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["LC_ALL"] = "C"
        env["PYTHONHASHSEED"] = "0"
        return subprocess.run(
            [sys.executable, str(ROOT_DIR / "run_app.py"), "--blackbox", str(path)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def _payload(self, case_id: str | None = "CLI-PARITY") -> dict[str, Any]:
        payload: dict[str, Any] = {
            "documents": [
                {"doc_id": "D1", "doc_type": "bill", "event_date": "2026-10-01", "stated_balance": "400.00"},
                {"doc_id": "D2", "doc_type": "eca_notice", "event_date": "2026-10-20", "stated_balance": "550.00"},
            ]
        }
        if case_id is not None:
            payload["case_id"] = case_id
        return payload

    def test_cli_stdout_matches_library_and_stderr_empty(self) -> None:
        payload = self._payload("CLI-PARITY-1")
        direct = reconstruct_timeline("CLI-PARITY-1", parse_forensic_documents(payload["documents"])).to_dict()
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(payload, tf)
            tmp = Path(tf.name)
        try:
            proc = self._run_blackbox_cli(tmp)
        finally:
            tmp.unlink(missing_ok=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertEqual(json.loads(proc.stdout), direct)

    def test_cli_missing_case_id_defaults_to_file_stem(self) -> None:
        payload = self._payload(case_id=None)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, prefix="bbcase_") as tf:
            json.dump(payload, tf)
            tmp = Path(tf.name)
        try:
            direct = reconstruct_timeline(tmp.stem, parse_forensic_documents(payload["documents"])).to_dict()
            proc = self._run_blackbox_cli(tmp)
        finally:
            tmp.unlink(missing_ok=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        cli_out = json.loads(proc.stdout)
        self.assertEqual(cli_out["case_id"], tmp.stem)
        self.assertEqual(cli_out, direct)

    def test_cli_empty_documents_yields_empty_deterministic_report(self) -> None:
        payload = {"case_id": "CLI-EMPTY", "documents": []}
        direct = reconstruct_timeline("CLI-EMPTY", parse_forensic_documents([])).to_dict()
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(payload, tf)
            tmp = Path(tf.name)
        try:
            proc1 = self._run_blackbox_cli(tmp)
            proc2 = self._run_blackbox_cli(tmp)
        finally:
            tmp.unlink(missing_ok=True)
        for proc in (proc1, proc2):
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertEqual(json.loads(proc.stdout), direct)
        self.assertEqual(proc1.stdout, proc2.stdout)

    def test_cli_malformed_json_returns_nonzero(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            tf.write("{not-json")
            tmp = Path(tf.name)
        try:
            proc = self._run_blackbox_cli(tmp)
        finally:
            tmp.unlink(missing_ok=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(proc.stderr.strip())

    def test_cli_missing_file_returns_nonzero(self) -> None:
        missing = ROOT_DIR / "data" / "no_such_blackbox_fixture.json"
        proc = self._run_blackbox_cli(missing)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(proc.stderr.strip())



class BenchmarkPrecedenceContractTests(unittest.TestCase):
    """Contract for plan-year-pinned benchmark precedence (reference_data/engine seam)."""

    def setUp(self) -> None:
        self.rating_area_table = {
            2026: {"RA3": {"99214": "140.00"}},
            2027: {"RA3": {"99214": "155.25"}},
        }
        self.base_mpfs = {
            2026: {"99214": "120.00", "99213": "90.00"},
            2027: {"99214": "126.00", "99213": "93.00"},
        }
        self.gpci = {
            2026: {"RA3": {"work": "1.00", "pe": "1.00", "mp": "1.00"}},
            2027: {"RA3": {"work": "1.05", "pe": "1.00", "mp": "0.90"}},
        }

    def test_explicit_beats_rating_area_and_gpci(self) -> None:
        res = resolve_benchmark_reference(
            cpt_code="99214",
            plan_year=2027,
            rating_area="RA3",
            explicit_benchmark="210.50",
            rating_area_table=self.rating_area_table,
            base_mpfs_table=self.base_mpfs,
            gpci_multiplier_table=self.gpci,
        )
        self.assertEqual(res.amount, Decimal("210.50"))
        self.assertEqual(res.source, "explicit_override")
        self.assertEqual(res.plan_year, 2027)

    def test_rating_area_table_pins_plan_year(self) -> None:
        r26 = resolve_benchmark_reference(
            cpt_code="99214",
            plan_year=2026,
            rating_area="ra3",
            rating_area_table=self.rating_area_table,
            base_mpfs_table=self.base_mpfs,
            gpci_multiplier_table=self.gpci,
        )
        r27 = resolve_benchmark_reference(
            cpt_code="99214",
            plan_year=2027,
            rating_area="RA3",
            rating_area_table=self.rating_area_table,
            base_mpfs_table=self.base_mpfs,
            gpci_multiplier_table=self.gpci,
        )
        self.assertEqual((r26.amount, r26.source, r26.rating_area), (Decimal("140.00"), "rating_area_table", "RA3"))
        self.assertEqual((r27.amount, r27.source, r27.rating_area), (Decimal("155.25"), "rating_area_table", "RA3"))

    def test_gpci_mpfs_fallback_when_ra_entry_missing(self) -> None:
        res = resolve_benchmark_reference(
            cpt_code="99213",
            plan_year=2027,
            rating_area="RA3",
            rating_area_table=self.rating_area_table,
            base_mpfs_table=self.base_mpfs,
            gpci_multiplier_table=self.gpci,
        )
        # 126? no, 99213 base 2027 is 93.00; composite (1.05+1.00+0.90)/3 = 0.983333...
        # 93.00 * 0.983333... = 91.45
        self.assertEqual(res.amount, Decimal("91.45"))
        self.assertEqual(res.source, "gpci_mpfs_fallback")

    def test_base_mpfs_fallback_without_ra_or_gpci_is_plan_year_pinned(self) -> None:
        r26 = resolve_benchmark_reference(
            cpt_code="99214",
            plan_year=2026,
            rating_area=None,
            rating_area_table=self.rating_area_table,
            base_mpfs_table=self.base_mpfs,
            gpci_multiplier_table={},
        )
        r27 = resolve_benchmark_reference(
            cpt_code="99214",
            plan_year=2027,
            rating_area=None,
            rating_area_table=self.rating_area_table,
            base_mpfs_table=self.base_mpfs,
            gpci_multiplier_table={},
        )
        self.assertEqual((r26.amount, r26.source, r26.plan_year), (Decimal("120.00"), "base_mpfs_table", 2026))
        self.assertEqual((r27.amount, r27.source, r27.plan_year), (Decimal("126.00"), "base_mpfs_table", 2027))

    def test_component_wise_gpci_mpfs_uses_real_cms_formula(self) -> None:
        # Real CMS 2026: 99284 work 2.74, PE nonfac 0.45, MP 0.35, CF(non-QP) 33.4009
        base = {2026: {"99284": {"work_rvu": "2.74", "pe_rvu_nonfacility": "0.45", "mp_rvu": "0.35"}}}
        gpci = {
            2026: {
                "RA4": {"work": "1.000", "pe": "0.918", "mp": "0.945"},  # Rest of PA
                "RA8": {"work": "1.018", "pe": "1.041", "mp": "1.193"},  # Philadelphia
            }
        }
        cfs = {2026: "33.4009"}
        rest = resolve_benchmark_reference(
            cpt_code="99284", plan_year=2026, rating_area="RA4",
            base_mpfs_table=base, gpci_multiplier_table=gpci, conversion_factors=cfs,
        )
        philly = resolve_benchmark_reference(
            cpt_code="99284", plan_year=2026, rating_area="RA8",
            base_mpfs_table=base, gpci_multiplier_table=gpci, conversion_factors=cfs,
        )
        self.assertEqual((rest.amount, rest.source), (Decimal("116.36"), "gpci_mpfs_component"))
        self.assertEqual((philly.amount, philly.source), (Decimal("122.76"), "gpci_mpfs_component"))

    def test_rejects_float_and_bool_overrides_and_unsupported_year(self) -> None:
        res_bool = resolve_benchmark_reference(
            cpt_code="99213",
            plan_year=2026,
            rating_area="RA3",
            explicit_benchmark=True,
            base_mpfs_table=self.base_mpfs,
            gpci_multiplier_table=self.gpci,
        )
        self.assertEqual(res_bool.source, "gpci_mpfs_fallback")

        res_float = resolve_benchmark_reference(
            cpt_code="99213",
            plan_year=2026,
            rating_area="RA3",
            explicit_benchmark=90.5,
            base_mpfs_table=self.base_mpfs,
            gpci_multiplier_table=self.gpci,
        )
        self.assertEqual(res_float.source, "gpci_mpfs_fallback")

        with self.assertRaises(ValueError):
            resolve_benchmark_reference(cpt_code="99214", plan_year=2025, rating_area="RA3")
        with self.assertRaises(ValueError):
            resolve_benchmark_reference(cpt_code="99214", plan_year=True, rating_area="RA3")

    def test_engine_seam_and_empty_tables_fallback(self) -> None:
        res = resolve_line_benchmark(
            {"cpt_code": "99214", "plan_year": 2026},
            {"rating_area": "RA9"},
        )
        self.assertEqual((res.amount, res.source, res.reason), (Decimal("0.00"), "missing_fallback", "no_explicit_ra_or_base_match"))

        explicit = resolve_line_benchmark(
            {"cpt_code": "99214", "mpfs_benchmark_amount": "150.00"},
            None,
        )
        self.assertEqual((explicit.amount, explicit.source), (Decimal("150.00"), "explicit_override"))



class BenchmarkContextIntegrationTests(unittest.TestCase):
    """End-to-end: engine resolves using reference-data context tables (plan-year pinned)."""

    def tearDown(self) -> None:
        load_all_reference_data.cache_clear()

    def test_engine_uses_rating_area_table_and_plan_year(self) -> None:
        from med_audit import reference_data as rd
        original = rd.load_all_reference_data

        def fake():
            base = original.__wrapped__() if hasattr(original, "__wrapped__") else {}
            base = dict(base)
            base["mpfs_benchmarks"] = {
                "year": 2026,
                "codes": {"99214": {"mpfs_usd": "120.00"}},
                "rating_area_benchmarks": {
                    "2026": {"RA3": {"99214": "140.00"}},
                    "2027": {"RA3": {"99214": "155.25"}},
                },
                "gpci": {"2027": {"RA3": {"work": "1.05", "pe": "1.00", "mp": "0.90"}}},
            }
            return base

        rd.load_all_reference_data.cache_clear()
        rd.load_all_reference_data = fake  # type: ignore[assignment]
        try:
            engine = ForensicAuditEngine()
            raw_2027 = RawClaimInput(
                case_id="CTX-RA-2027",
                audit_date=date(2027, 1, 15),
                state="PA",
                cpt_code="99214",
                plan_year=2027,
                rating_area="RA3",
                billed_amount=Decimal("300.00"),
                demanded_amount=Decimal("300.00"),
            )
            report, _ = engine.audit(raw_2027)
            self.assertEqual(report.financial_summary["mpfs_benchmark_amount"], "155.25")
            self.assertEqual(report.financial_summary["benchmark_source"], "rating_area_table")
            self.assertEqual(report.financial_summary["benchmark_plan_year"], "2027")
            self.assertEqual(report.financial_summary["benchmark_rating_area"], "RA3")

            raw_2026 = RawClaimInput(
                case_id="CTX-RA-2026",
                audit_date=date(2026, 1, 15),
                state="PA",
                cpt_code="99214",
                plan_year=2026,
                rating_area="RA3",
                billed_amount=Decimal("300.00"),
                demanded_amount=Decimal("300.00"),
            )
            report26, _ = engine.audit(raw_2026)
            self.assertEqual(report26.financial_summary["mpfs_benchmark_amount"], "140.00")
            self.assertEqual(report26.financial_summary["benchmark_source"], "rating_area_table")
        finally:
            rd.load_all_reference_data = original  # type: ignore[assignment]
            rd.load_all_reference_data.cache_clear()

    def test_engine_uses_gpci_fallback_when_ra_benchmark_missing(self) -> None:
        from med_audit import reference_data as rd
        original = rd.load_all_reference_data

        def fake():
            base = original.__wrapped__() if hasattr(original, "__wrapped__") else {}
            base = dict(base)
            base["mpfs_benchmarks"] = {
                "by_year": {
                    "2027": {"codes": {"99213": {"mpfs_usd": "93.00"}}},
                },
                "gpci": {"2027": {"RA3": {"work": "1.05", "pe": "1.00", "mp": "0.90"}}},
            }
            return base

        rd.load_all_reference_data.cache_clear()
        rd.load_all_reference_data = fake  # type: ignore[assignment]
        try:
            engine = ForensicAuditEngine()
            raw = RawClaimInput(
                case_id="CTX-GPCI",
                audit_date=date(2027, 2, 1),
                state="PA",
                cpt_code="99213",
                plan_year=2027,
                rating_area="RA3",
                billed_amount=Decimal("200.00"),
                demanded_amount=Decimal("200.00"),
            )
            report, _ = engine.audit(raw)
            self.assertEqual(report.financial_summary["mpfs_benchmark_amount"], "91.45")
            self.assertEqual(report.financial_summary["benchmark_source"], "gpci_mpfs_fallback")
        finally:
            rd.load_all_reference_data = original  # type: ignore[assignment]
            rd.load_all_reference_data.cache_clear()



class IntakeAndProvenanceTests(unittest.TestCase):
    def test_intake_parses_plan_year_rating_area_county(self) -> None:
        claims = parse_json_claims(json.dumps({
            "case_id": "INTAKE-1",
            "audit_date": "2026-12-30",
            "plan_year": "2027",
            "rating_area": "ra3",
            "county": " Allegheny ",
            "cpt_code": "99284",
            "billed_amount": "100.00",
            "demanded_amount": "100.00",
        }))
        self.assertEqual(len(claims), 1)
        c = claims[0]
        self.assertEqual(c.plan_year, 2027)
        self.assertEqual(c.rating_area, "RA3")
        self.assertEqual(c.county, "Allegheny")
        self.assertEqual(c.cpt_code, "99284")

    def test_intake_rejects_unsupported_plan_year(self) -> None:
        with self.assertRaises(ValueError):
            claim_from_mapping({"case_id":"X","audit_date":"2026-01-01","plan_year":"2025"}, 1)
        with self.assertRaises(ValueError):
            claim_from_mapping({"case_id":"X","audit_date":"2026-01-01","plan_year":True}, 1)

    def test_engine_auto_resolves_county_to_rating_area_and_records_provenance(self) -> None:
        ra_lookup = rating_area_for_county("Allegheny")
        if not ra_lookup.get("found"):
            self.skipTest("PA rating-area reference data not present in workspace")
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="COUNTY-RA",
            audit_date=date(2026, 12, 30),
            state="PA",
            county="Allegheny",
            cpt_code="99999",
            billed_amount=Decimal("100.00"),
            demanded_amount=Decimal("100.00"),
        )
        report, _ = engine.audit(raw)
        self.assertEqual(report.financial_summary["benchmark_rating_area"], "RA4")
        self.assertEqual(report.financial_summary["county"], "Allegheny")
        self.assertEqual(report.financial_summary["county_fips"], "42003")
        self.assertEqual(report.financial_summary["benchmark_plan_year"], "2026")



class CliAuditParityTests(unittest.TestCase):
    def _run_cli(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["LC_ALL"] = "C"
        env["PYTHONHASHSEED"] = "0"
        return subprocess.run(
            [sys.executable, str(ROOT_DIR / "run_app.py"), *args],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def test_cli_json_audit_parity_and_exit_zero(self) -> None:
        payload = {
            "case_id": "CLI-AUDIT-1",
            "audit_date": "2026-12-30",
            "cpt_code": "99284",
            "billed_amount": "300.00",
            "demanded_amount": "300.00",
            "county": "Allegheny",
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(payload, tf)
            tmp = Path(tf.name)
        try:
            proc = self._run_cli(["--cli", str(tmp), "--format", "json"])
        finally:
            tmp.unlink(missing_ok=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(proc.stderr, "")
        out = json.loads(proc.stdout)
        self.assertIsInstance(out, list)
        self.assertEqual(out[0]["case_id"], "CLI-AUDIT-1")
        self.assertIn("benchmark_source", out[0]["financial_summary"])
        self.assertIn("benchmark_plan_year", out[0]["financial_summary"])
        # rating_area resolves when PA county reference data is present
        ra = out[0]["financial_summary"].get("benchmark_rating_area", "")
        self.assertIn(ra, {"RA4", ""})

    def test_cli_malformed_input_returns_nonzero(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            tf.write("{not-json")
            tmp = Path(tf.name)
        try:
            proc = self._run_cli(["--cli", str(tmp)])
        finally:
            tmp.unlink(missing_ok=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(proc.stderr.strip())



class PosAwareMpfsComponentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.entry = {
            "work_rvu": "2.74",
            "pe_rvu_nonfacility": "0.45",
            "pe_rvu_facility": "0.18",
            "mp_rvu": "0.35",
        }
        self.ra8_gpci = {"work": "1.018", "pe": "1.041", "mp": "1.193"}
        self.cf_2026 = "33.4009"

    def test_pos_11_office_uses_non_facility_pe_rvu(self) -> None:
        result = resolve_component_mpfs_amount(
            self.entry, self.ra8_gpci, self.cf_2026, pos_code="11"
        )
        self.assertIsNotNone(result)
        amount, meta = result
        expected = (
            (Decimal("2.74") * Decimal("1.018"))
            + (Decimal("0.45") * Decimal("1.041"))
            + (Decimal("0.35") * Decimal("1.193"))
        ) * Decimal("33.4009")
        self.assertEqual(amount, expected.quantize(Decimal("0.01")))
        self.assertEqual(meta["setting"], "non_facility")
        self.assertEqual(meta["pe_rvu_key"], "pe_rvu_nonfacility")

    def test_pos_23_er_uses_facility_pe_rvu(self) -> None:
        result = resolve_component_mpfs_amount(
            self.entry, self.ra8_gpci, self.cf_2026, pos_code="23"
        )
        self.assertIsNotNone(result)
        amount, meta = result
        expected = (
            (Decimal("2.74") * Decimal("1.018"))
            + (Decimal("0.18") * Decimal("1.041"))
            + (Decimal("0.35") * Decimal("1.193"))
        ) * Decimal("33.4009")
        self.assertEqual(amount, expected.quantize(Decimal("0.01")))
        self.assertEqual(meta["setting"], "facility")
        self.assertEqual(meta["pe_rvu_key"], "pe_rvu_facility")

    def test_facility_fallback_when_facility_pe_missing(self) -> None:
        entry = {
            "work_rvu": "2.74",
            "pe_rvu_nonfacility": "0.45",
            "mp_rvu": "0.35",
        }
        result = resolve_component_mpfs_amount(
            entry, self.ra8_gpci, self.cf_2026, pos_code="21"
        )
        self.assertIsNotNone(result)
        _, meta = result
        self.assertEqual(meta["setting"], "facility")
        self.assertEqual(meta["pe_rvu_key"], "pe_rvu_nonfacility")


if __name__ == "__main__":
    unittest.main()
