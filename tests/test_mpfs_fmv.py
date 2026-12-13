"""Tests for the MPFS FMV calculator and PA rating-area GPCI registry."""

from __future__ import annotations

import unittest
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from src.mpfs_fmv import (
    DEFAULT_PY2027_PA_GPCIS,
    GPCIMultiplier,
    MPFSItem,
    PA_RATING_AREA_COUNTIES,
    PARatingAreaRegistry,
    calculate_batch_fmv,
    calculate_fmv,
    load_mpfs_schedule_csv,
    normalize_county_name,
    summarize_by_rating_area,
)


class TestMPFSFairMarketValue(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = PARatingAreaRegistry()
        self.office_visit = MPFSItem(
            hcpcs_code="99214",
            work_rvu=Decimal("1.92"),
            non_facility_pe_rvu=Decimal("1.30"),
            facility_pe_rvu=Decimal("0.76"),
            mp_rvu=Decimal("0.15"),
            description="Office/outpatient visit est, level 4",
        )

    def test_all_nine_pa_rating_areas_present(self) -> None:
        expected_ras = [f"RA{i}" for i in range(1, 10)]
        self.assertEqual(list(PA_RATING_AREA_COUNTIES.keys()), expected_ras)
        self.assertEqual(list(DEFAULT_PY2027_PA_GPCIS.keys()), expected_ras)

        for ra_code in expected_ras:
            gpci = self.registry.get_multiplier(ra_code)
            self.assertEqual(gpci.rating_area, ra_code)
            self.assertEqual(gpci.plan_year, "PY2027")
            self.assertGreater(gpci.work_gpci, Decimal("0"))
            self.assertGreater(gpci.pe_gpci, Decimal("0"))
            self.assertGreater(gpci.mp_gpci, Decimal("0"))

    def test_county_to_rating_area_resolution(self) -> None:
        self.assertEqual(self.registry.resolve_county_ra("Philadelphia"), "RA8")
        self.assertEqual(self.registry.resolve_county_ra("Allegheny County"), "RA4")
        self.assertEqual(self.registry.resolve_county_ra("Lehigh"), "RA6")
        self.assertEqual(self.registry.resolve_county_ra("Erie"), "RA1")
        self.assertEqual(self.registry.resolve_county_ra("Dauphin"), "RA9")

        with self.assertRaises(KeyError):
            self.registry.resolve_county_ra("NotACounty")

    def test_non_facility_vs_facility_fmv_calculation(self) -> None:
        gpci_ra8 = self.registry.get_multiplier("RA8")
        cf = Decimal("35.00")

        non_fac = calculate_fmv(
            self.office_visit,
            gpci_ra8,
            is_facility=False,
            conversion_factor=cf,
            fmv_multiplier=Decimal("1.0"),
        )
        fac = calculate_fmv(
            self.office_visit,
            gpci_ra8,
            is_facility=True,
            conversion_factor=cf,
            fmv_multiplier=Decimal("1.0"),
        )

        # Non-facility PE RVU (1.30) exceeds facility PE RVU (0.76)
        self.assertGreater(non_fac.fair_market_value, fac.fair_market_value)
        self.assertEqual(non_fac.adjusted_work_rvu, Decimal("1.9546"))
        self.assertEqual(non_fac.adjusted_pe_rvu, Decimal("1.3546"))
        self.assertEqual(non_fac.adjusted_mp_rvu, Decimal("0.1673"))
        self.assertEqual(non_fac.total_adjusted_rvu, Decimal("3.4764"))
        self.assertEqual(non_fac.fair_market_value, Decimal("121.67"))

    def test_fmv_multiplier_and_batch_summary(self) -> None:
        gpci_ra3 = self.registry.get_multiplier("RA3")
        scaled = calculate_fmv(
            self.office_visit,
            gpci_ra3,
            is_facility=False,
            conversion_factor=Decimal("30.00"),
            fmv_multiplier=Decimal("1.25"),
        )
        self.assertEqual(scaled.base_mpfs_amount, Decimal("97.13"))
        self.assertEqual(scaled.fair_market_value, Decimal("121.41"))

        summary = summarize_by_rating_area(
            self.office_visit,
            self.registry,
            is_facility=False,
            conversion_factor=Decimal("32.3465"),
        )
        self.assertEqual(len(summary), 9)
        self.assertGreater(
            summary["RA8"].fair_market_value, summary["RA2"].fair_market_value
        )

        batch = calculate_batch_fmv(
            [self.office_visit],
            gpci_ra3,
            is_facility=True,
            conversion_factor=Decimal("32.3465"),
        )
        self.assertEqual(len(batch), 1)
        self.assertEqual(batch[0].hcpcs_code, "99214")

    def test_csv_schedule_and_gpci_override_loading(self) -> None:
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pfs_csv = tmp_path / "pfs.csv"
            pfs_csv.write_text(
                "hcpcs_code,work_rvu,non_facility_pe_rvu,facility_pe_rvu,mp_rvu,description\n"
                "27447,20.72,0.00,22.45,4.12,Total knee arthroplasty\n",
                encoding="utf-8",
            )
            gpci_csv = tmp_path / "pa_gpci.csv"
            gpci_csv.write_text(
                "rating_area,work_gpci,pe_gpci,mp_gpci,plan_year\n"
                "RA8,1.025,1.050,1.120,PY2027\n",
                encoding="utf-8",
            )

            schedule = load_mpfs_schedule_csv(pfs_csv)
            self.assertIn("27447", schedule)
            self.registry.load_gpci_csv(gpci_csv)

            updated_ra8 = self.registry.get_multiplier("RA8")
            self.assertEqual(updated_ra8.work_gpci, Decimal("1.025"))
            result = calculate_fmv(schedule["27447"], updated_ra8, is_facility=True)
            self.assertEqual(result.rating_area, "RA8")
            self.assertGreater(result.fair_market_value, Decimal("0"))

    def test_invalid_inputs_raise(self) -> None:
        with self.assertRaises(ValueError):
            GPCIMultiplier("RA10", Decimal("1.0"), Decimal("1.0"), Decimal("1.0"))
        with self.assertRaises(ValueError):
            GPCIMultiplier("RA1", Decimal("0"), Decimal("1.0"), Decimal("1.0"))
        with self.assertRaises(ValueError):
            calculate_fmv(
                self.office_visit,
                self.registry.get_multiplier("RA1"),
                conversion_factor=Decimal("-1.0"),
            )

    def test_county_lookup_normalizes_case_whitespace_and_suffix(self) -> None:
        for raw in (
            "  lehigh county ",
            "LEHIGH",
            "Lehigh",
            "Lehigh   County",
            "Lehigh County, PA",
            "lehigh, pa",
        ):
            with self.subTest(raw):
                self.assertEqual(self.registry.resolve_county_ra(raw), "RA6")
        self.assertEqual(self.registry.resolve_county_ra("McKean"), "RA1")
        self.assertEqual(normalize_county_name("St. Clair County"), "st clair")
        self.assertEqual(normalize_county_name("  O'Brien "), "o brien")

        for bad in ("", "   ", "NotACounty"):
            with self.subTest(bad):
                with self.assertRaises(KeyError):
                    self.registry.resolve_county_ra(bad)

    def test_rating_area_code_resolution(self) -> None:
        cases = {
            "RA3": "RA3",
            "ra3": "RA3",
            " 3 ": "RA3",
            "Lehigh County, PA": "RA6",
            "Bucks": "RA8",
        }
        for value, expected in cases.items():
            with self.subTest(value):
                self.assertEqual(self.registry.resolve_rating_area(value), expected)

        for bad in ("", "RA10", "10", "Cook County, IL"):
            with self.subTest(bad):
                with self.assertRaises(KeyError):
                    self.registry.resolve_rating_area(bad)

    def test_csv_headers_are_normalized_and_aliases_resolve(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "pfs.csv"
            path.write_text(
                " HCPCS_CODE , Work RVU , pe_rvu_nonfac , pe_rvu_fac , MP RVU , description \n"
                "99214,1.92,1.30,0.76,0.15,Visit\n",
                encoding="utf-8",
            )
            schedule = load_mpfs_schedule_csv(path)
            self.assertIn("99214", schedule)
            self.assertEqual(
                schedule["99214"].non_facility_pe_rvu, Decimal("1.30")
            )

    def test_csv_missing_required_column_names_column(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "pfs.csv"
            path.write_text(
                "hcpcs_code,work_rvu,non_facility_pe_rvu,facility_pe_rvu\n"
                "99214,1.92,1.30,0.76\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "mp_rvu"):
                load_mpfs_schedule_csv(path)

    def test_csv_short_row_and_invalid_decimal_raise_with_context(self) -> None:
        with TemporaryDirectory() as tmp:
            short = Path(tmp) / "short.csv"
            short.write_text(
                "hcpcs_code,work_rvu,non_facility_pe_rvu,facility_pe_rvu,mp_rvu\n"
                "99214,1.92,1.30\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "row 2"):
                load_mpfs_schedule_csv(short)

            bad = Path(tmp) / "bad.csv"
            bad.write_text(
                "hcpcs_code,work_rvu,non_facility_pe_rvu,facility_pe_rvu,mp_rvu\n"
                "99214,oops,1.30,0.76,0.15\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "work_rvu"):
                load_mpfs_schedule_csv(bad)

    def test_csv_facility_mode_requires_only_needed_pe_column(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "pfs.csv"
            path.write_text(
                "hcpcs_code,work_rvu,facility_pe_rvu,mp_rvu\n"
                "99214,1.92,0.76,0.15\n",
                encoding="utf-8",
            )
            schedule = load_mpfs_schedule_csv(path, is_facility=True)
            self.assertEqual(schedule["99214"].facility_pe_rvu, Decimal("0.76"))
            self.assertEqual(
                schedule["99214"].non_facility_pe_rvu, Decimal("0")
            )
            with self.assertRaisesRegex(ValueError, "non_facility_pe_rvu"):
                load_mpfs_schedule_csv(path, is_facility=False)

    def test_gpci_csv_missing_column_and_bad_row(self) -> None:
        with TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.csv"
            missing.write_text(
                "rating_area,work_gpci,pe_gpci\nRA1,1.0,0.9\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "mp_gpci"):
                self.registry.load_gpci_csv(missing)

            bad = Path(tmp) / "bad.csv"
            bad.write_text(
                "rating_area,work_gpci,pe_gpci,mp_gpci\nRA1,1.0,0.9,oops\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "row 2"):
                self.registry.load_gpci_csv(bad)

    def test_all_rating_areas_resolve_distinctly_without_mutation(self) -> None:
        multipliers = {
            ra: self.registry.get_multiplier(ra) for ra in PA_RATING_AREA_COUNTIES
        }
        before = {
            ra: (m.work_gpci, m.pe_gpci, m.mp_gpci)
            for ra, m in multipliers.items()
        }
        results = {
            ra: calculate_fmv(
                self.office_visit, m, conversion_factor=Decimal("32.3465")
            )
            for ra, m in multipliers.items()
        }
        self.assertEqual(set(results), set(PA_RATING_AREA_COUNTIES))
        self.assertTrue(all(r.fair_market_value > 0 for r in results.values()))
        self.assertGreater(
            results["RA8"].fair_market_value, results["RA2"].fair_market_value
        )
        self.assertEqual(
            len({r.fair_market_value for r in results.values()}), 9
        )
        after = {
            ra: (m.work_gpci, m.pe_gpci, m.mp_gpci)
            for ra, m in multipliers.items()
        }
        self.assertEqual(before, after)

    def test_ra3_baseline_regression(self) -> None:
        result = calculate_fmv(
            self.office_visit,
            self.registry.get_multiplier("RA3"),
            conversion_factor=Decimal("30.00"),
            fmv_multiplier=Decimal("1.25"),
        )
        self.assertEqual(result.total_adjusted_rvu, Decimal("3.2375"))
        self.assertEqual(result.base_mpfs_amount, Decimal("97.13"))
        self.assertEqual(result.fair_market_value, Decimal("121.41"))

    def test_ra1_ra9_rounding_matrix_both_modes(self) -> None:
        conversion_factor = Decimal("32.3465")
        fmv_multiplier = Decimal("1.25")
        for ra_code in PA_RATING_AREA_COUNTIES:
            gpci = self.registry.get_multiplier(ra_code)
            for is_facility in (False, True):
                with self.subTest(ra=ra_code, facility=is_facility):
                    result = calculate_fmv(
                        self.office_visit,
                        gpci,
                        is_facility=is_facility,
                        conversion_factor=conversion_factor,
                        fmv_multiplier=fmv_multiplier,
                    )
                    pe_rvu = self.office_visit.pe_rvu_for_setting(is_facility)
                    raw_rvu = (
                        self.office_visit.work_rvu * gpci.work_gpci
                        + pe_rvu * gpci.pe_gpci
                        + self.office_visit.mp_rvu * gpci.mp_gpci
                    )
                    expected_base = (raw_rvu * conversion_factor).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    expected_fmv = (expected_base * fmv_multiplier).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    self.assertEqual(result.base_mpfs_amount, expected_base)
                    self.assertEqual(result.fair_market_value, expected_fmv)
                    self.assertEqual(
                        result.fair_market_value.as_tuple().exponent, -2
                    )
                    self.assertEqual(
                        result.total_adjusted_rvu.as_tuple().exponent, -4
                    )

    def test_zero_rvu_components_are_valid(self) -> None:
        all_zero = MPFSItem(
            "00000", Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0")
        )
        zero_result = calculate_fmv(
            all_zero, self.registry.get_multiplier("RA3"), is_facility=True
        )
        self.assertEqual(zero_result.fair_market_value, Decimal("0.00"))
        self.assertEqual(zero_result.total_adjusted_rvu, Decimal("0.0000"))

        zero_facility_pe = MPFSItem(
            "99214",
            Decimal("1.00"),
            Decimal("1.00"),
            Decimal("0"),
            Decimal("0.10"),
        )
        result = calculate_fmv(
            zero_facility_pe,
            self.registry.get_multiplier("RA3"),
            is_facility=True,
        )
        self.assertGreater(result.fair_market_value, Decimal("0.00"))

    def test_float_inputs_are_parsed_via_str(self) -> None:
        item = MPFSItem("99214", 0.1, 0.2, 0.3, 0.4)  # type: ignore[arg-type]
        self.assertEqual(item.work_rvu, Decimal("0.1"))
        self.assertEqual(item.non_facility_pe_rvu, Decimal("0.2"))
        self.assertEqual(item.facility_pe_rvu, Decimal("0.3"))
        self.assertEqual(item.mp_rvu, Decimal("0.4"))

    def test_duplicate_hcpcs_rows_are_rejected(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "dup.csv"
            path.write_text(
                "hcpcs_code,work_rvu,non_facility_pe_rvu,facility_pe_rvu,mp_rvu\n"
                "99214,1.0,0.5,0.4,0.1\n"
                "99214,1.0,0.5,0.4,0.1\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate HCPCS"):
                load_mpfs_schedule_csv(path)

    def test_empty_header_row_is_rejected(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.csv"
            path.write_text("\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_mpfs_schedule_csv(path)

    def test_non_numeric_csv_cell_reports_context(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            path.write_text(
                "hcpcs_code,work_rvu,non_facility_pe_rvu,facility_pe_rvu,mp_rvu\n"
                "99214,N/A,1.30,0.76,0.15\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "work_rvu"):
                load_mpfs_schedule_csv(path)


if __name__ == "__main__":
    unittest.main()
