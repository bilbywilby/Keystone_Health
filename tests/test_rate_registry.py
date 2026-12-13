"""Tests for the verified rate-table and GPCI registry."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from src.rate_registry import (
    UNABLE_TO_ASSESS,
    GpciEntry,
    GpciRegistry,
    RateRegistryError,
    RateTable,
    UnverifiedGpciError,
    VarianceThresholds,
    evaluate_benchmark_variance,
    evaluate_rate_variance,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def _rate_payload() -> dict:
    return json.loads((FIXTURES / "sample_rates.json").read_text(encoding="utf-8"))


def _gpci_payload() -> list:
    return json.loads((FIXTURES / "pa_gpci.json").read_text(encoding="utf-8"))


def _verified_registry() -> GpciRegistry:
    """Fixture registry with a synthetic verified RA3 entry (unit-test locality)."""
    entries = {
        entry.rating_area: entry
        for entry in GpciRegistry.from_list(_gpci_payload()).entries.values()
    }
    ra3 = entries["RA3"]
    entries["RA3"] = GpciEntry(
        rating_area="RA3",
        gpci_work=ra3.gpci_work,
        gpci_pe=ra3.gpci_pe,
        gpci_mp=ra3.gpci_mp,
        effective_year=ra3.effective_year,
        verification_status="verified",
        source_ref="unit-test locality",
        mac="TEST-MAC",
        locality_number="01",
        work_gpci_floor_applied=False,
    )
    return GpciRegistry(entries=entries)


class RateTableTests(unittest.TestCase):
    def setUp(self) -> None:
        self.table = RateTable.load(FIXTURES / "sample_rates.json")

    def test_loads_fixture_with_deterministic_digest(self) -> None:
        second = RateTable.load(FIXTURES / "sample_rates.json")
        self.assertEqual(self.table.metadata.rate_year, "PY2027")
        self.assertEqual(self.table.metadata.jurisdiction, "PA")
        self.assertEqual(self.table.metadata.conversion_factor, Decimal("32.3465"))
        self.assertEqual(self.table.sha256(), second.sha256())
        self.assertEqual(len(self.table.sha256()), 64)

    def test_conversion_factor_required_and_positive(self) -> None:
        missing = _rate_payload()
        del missing["metadata"]["conversion_factor"]
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(missing)

        zero = _rate_payload()
        zero["metadata"]["conversion_factor"] = "0"
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(zero)

    def test_rates_must_reconcile_with_rvus(self) -> None:
        bad = _rate_payload()
        bad["rates"]["99214"]["base_rate"] = "999.99"
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(bad)

    def test_get_code_and_effectiveness(self) -> None:
        entry = self.table.get("99214")
        self.assertEqual(entry.code, "99214")
        self.assertEqual(self.table.get(" 99214 ", date(2026, 6, 1)).code, "99214")
        self.assertTrue(entry.is_effective_on(date(2026, 1, 1)))
        self.assertTrue(entry.is_effective_on(date(2027, 12, 31)))

    def test_unknown_or_expired_code_is_rejected(self) -> None:
        with self.assertRaises(RateRegistryError):
            self.table.get("99999")
        with self.assertRaises(RateRegistryError):
            self.table.get("99214", date(2028, 1, 1))

    def test_invalid_table_shapes(self) -> None:
        for bad in ([], {"metadata": {}}, {"rates": {}}, {"metadata": {}, "rates": {}, "x": 1}):
            with self.subTest(bad=bad):
                with self.assertRaises(RateRegistryError):
                    RateTable.from_dict(bad)

    def test_invalid_metadata(self) -> None:
        bad = _rate_payload()
        bad["metadata"]["schema_version"] = "9.9"
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(bad)

        missing = _rate_payload()
        del missing["metadata"]["rate_year"]
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(missing)

        unknown = _rate_payload()
        unknown["metadata"]["bogus"] = 1
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(unknown)

    def test_invalid_rate_entries(self) -> None:
        negative = _rate_payload()
        negative["rates"]["99214"]["base_rate"] = "-1.00"
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(negative)

        bad_dates = _rate_payload()
        bad_dates["rates"]["99214"]["expiration_date"] = "2025-01-01"
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(bad_dates)

        unknown = _rate_payload()
        unknown["rates"]["99214"]["bogus"] = 1
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(unknown)

        repeated = _rate_payload()
        repeated["rates"]["99214"]["code"] = "99214"
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(repeated)

    def test_duplicate_json_key_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dup.json"
            path.write_text(
                '{"metadata": {"a": 1, "a": 2}, "rates": {}}', encoding="utf-8"
            )
            with self.assertRaises(RateRegistryError):
                RateTable.load(path)


class GpciRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = GpciRegistry.from_list(_gpci_payload())

    def test_verified_area_resolves_with_locality_provenance(self) -> None:
        entry = _verified_registry().get("ra3")
        self.assertEqual(entry.rating_area, "RA3")
        self.assertTrue(entry.is_verified)
        self.assertEqual(entry.medicare_locality_key, "TEST-MAC:01")
        self.assertFalse(entry.work_gpci_floor_applied)

    def test_unverified_area_fails_loudly_unless_allowed(self) -> None:
        with self.assertRaises(UnverifiedGpciError):
            self.registry.get("RA3")
        entry = self.registry.get("RA1", require_verified=False)
        self.assertEqual(entry.verification_status, "unverified")
        self.assertIsNone(entry.medicare_locality_key)

    def test_invalid_entries(self) -> None:
        with self.assertRaises(RateRegistryError):
            self.registry.get("RA10")
        with self.assertRaises(RateRegistryError):
            GpciEntry("RA3", Decimal("1.0"), Decimal("0.9"), Decimal("0.9"), "PY2027", "rumored")
        with self.assertRaises(RateRegistryError):
            GpciEntry("RA3", Decimal("0"), Decimal("0.9"), Decimal("0.9"), "PY2027")
        with self.assertRaises(RateRegistryError):
            GpciRegistry.from_list([])
        with self.assertRaises(RateRegistryError):
            GpciRegistry.from_list([_gpci_payload()[2], _gpci_payload()[2]])

    def test_verified_requires_locality_and_floor_provenance(self) -> None:
        with self.assertRaises(RateRegistryError):
            GpciEntry("RA3", Decimal("1.0"), Decimal("0.9"), Decimal("0.9"), "PY2027", "verified")
        with self.assertRaises(RateRegistryError):
            GpciEntry(
                "RA3", Decimal("1.0"), Decimal("0.9"), Decimal("0.9"), "PY2027",
                "verified", mac="TEST-MAC", locality_number="01",
            )
        with self.assertRaises(RateRegistryError):
            GpciEntry(
                "RA3", Decimal("1.0"), Decimal("0.9"), Decimal("0.9"), "PY2027",
                "verified", mac="TEST-MAC", locality_number="01",
                work_gpci_floor_applied="yes",  # type: ignore[arg-type]
            )


class VarianceTests(unittest.TestCase):
    def test_threshold_boundaries(self) -> None:
        thresholds = VarianceThresholds()
        self.assertEqual(thresholds.classify(Decimal("0.1499")), "PASS")
        self.assertEqual(thresholds.classify(Decimal("0.1500")), "POTENTIAL_AUDIT")
        self.assertEqual(thresholds.classify(Decimal("0.4000")), "POTENTIAL_AUDIT")
        self.assertEqual(thresholds.classify(Decimal("0.4001")), "CRITICAL_VARIANCE")

    def test_invalid_threshold_ordering(self) -> None:
        with self.assertRaises(RateRegistryError):
            VarianceThresholds(
                pass_max_ratio=Decimal("0.5"),
                audit_min_ratio=Decimal("0.2"),
                critical_min_ratio=Decimal("0.4"),
            )
        with self.assertRaises(RateRegistryError):
            VarianceThresholds(critical_min_ratio=Decimal("-1"))

    def test_benchmark_variance_carries_provenance(self) -> None:
        result = evaluate_benchmark_variance(
            actual_amount="120.00",
            benchmark_amount=Decimal("100.00"),
            benchmark_source="MPFS:GPCI:RA3",
        )
        self.assertEqual(result.variance_amount, Decimal("20.00"))
        self.assertEqual(result.variance_ratio, Decimal("0.2000"))
        self.assertEqual(result.flag, "POTENTIAL_AUDIT")
        self.assertEqual(result.benchmark_source, "MPFS:GPCI:RA3")
        self.assertEqual(result.benchmark_amount, Decimal("100.00"))

    def test_zero_or_negative_benchmark_is_unable_to_assess(self) -> None:
        for bad in (Decimal("0.00"), Decimal("-1.00")):
            with self.subTest(bad=bad):
                result = evaluate_benchmark_variance(
                    actual_amount=Decimal("10.00"),
                    benchmark_amount=bad,
                    benchmark_source="x",
                )
                self.assertEqual(result.flag, UNABLE_TO_ASSESS)
                self.assertIsNone(result.variance_ratio)
                self.assertIsNone(result.variance_amount)
        with self.assertRaises(RateRegistryError):
            evaluate_benchmark_variance(
                actual_amount=Decimal("-1.00"),
                benchmark_amount=Decimal("10.00"),
                benchmark_source="x",
            )


class RateVarianceWiringTests(unittest.TestCase):
    def setUp(self) -> None:
        self.table = RateTable.load(FIXTURES / "sample_rates.json")
        self.gpci = _verified_registry()
        self.unverified_gpci = GpciRegistry.from_list(_gpci_payload())

    def test_wires_rate_and_gpci_into_benchmark(self) -> None:
        result = evaluate_rate_variance(
            rate_table=self.table,
            gpci_registry=self.gpci,
            code="99214",
            actual_amount=Decimal("120.00"),
            rating_area="RA3",
            is_facility=False,
            service_date=date(2026, 6, 1),
        )
        self.assertIsNotNone(result.benchmark_amount)
        self.assertEqual(result.gpci_status, "verified")
        self.assertIn("GPCI:RA3:PY2027:verified", result.benchmark_source)
        self.assertIn(result.flag, {"PASS", "POTENTIAL_AUDIT", "CRITICAL_VARIANCE"})

    def test_benchmark_weights_each_gpci_component(self) -> None:
        common = dict(
            rate_table=self.table,
            code="99214",
            actual_amount=Decimal("120.00"),
            is_facility=False,
            service_date=date(2026, 6, 1),
        )
        baseline = evaluate_rate_variance(gpci_registry=self.gpci, rating_area="RA3", **common)

        entries = dict(self.gpci.entries)
        ra3 = entries["RA3"]
        entries["RA3"] = GpciEntry(
            "RA3", ra3.gpci_work, ra3.gpci_pe + Decimal("1.0"), ra3.gpci_mp,
            ra3.effective_year, "verified", ra3.source_ref,
            mac=ra3.mac, locality_number=ra3.locality_number,
            work_gpci_floor_applied=ra3.work_gpci_floor_applied,
        )
        bumped = evaluate_rate_variance(
            gpci_registry=GpciRegistry(entries=entries), rating_area="RA3", **common
        )
        # PE RVU 1.30 x +1.0 GPCI x CF 32.3465 = +42.05
        self.assertEqual(
            bumped.benchmark_amount - baseline.benchmark_amount, Decimal("42.05")
        )

    def test_missing_or_expired_rate_is_unable_to_assess(self) -> None:
        missing = evaluate_rate_variance(
            rate_table=self.table,
            gpci_registry=self.gpci,
            code="99999",
            actual_amount=Decimal("100.00"),
            rating_area="RA3",
        )
        self.assertEqual(missing.flag, UNABLE_TO_ASSESS)
        self.assertIsNone(missing.benchmark_amount)
        self.assertIsNone(missing.variance_ratio)

        expired = evaluate_rate_variance(
            rate_table=self.table,
            gpci_registry=self.gpci,
            code="99214",
            actual_amount=Decimal("100.00"),
            rating_area="RA3",
            service_date=date(2028, 1, 1),
        )
        self.assertEqual(expired.flag, UNABLE_TO_ASSESS)

    def test_unverified_gpci_raises_by_default(self) -> None:
        with self.assertRaises(UnverifiedGpciError):
            evaluate_rate_variance(
                rate_table=self.table,
                gpci_registry=self.unverified_gpci,
                code="99214",
                actual_amount=Decimal("100.00"),
                rating_area="RA1",
            )
        result = evaluate_rate_variance(
            rate_table=self.table,
            gpci_registry=self.unverified_gpci,
            code="99214",
            actual_amount=Decimal("100.00"),
            rating_area="RA1",
            require_verified_gpci=False,
        )
        self.assertEqual(result.gpci_status, "unverified")


if __name__ == "__main__":
    unittest.main()
