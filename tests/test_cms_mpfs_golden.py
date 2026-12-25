"""Golden-fixture tests for MPFS rate reconciliation and GPCI variance math."""

from __future__ import annotations

import json
import unittest
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from src.rate_registry import (
    UNABLE_TO_ASSESS,
    GpciRegistry,
    RateRegistryError,
    RateTable,
    UnverifiedGpciError,
    evaluate_benchmark_variance,
    evaluate_rate_variance,
)

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "cms_mpfs_golden.json"
CENT = Decimal("0.01")


def _golden_payload() -> dict:
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def _split_gpci(payload: dict) -> tuple[dict, dict]:
    gpci = payload.pop("gpci")
    return payload, gpci


def load_golden() -> tuple[RateTable, GpciRegistry]:
    payload, gpci = _split_gpci(_golden_payload())
    return RateTable.from_dict(payload), GpciRegistry.from_list([gpci])


class GoldenReconciliationTests(unittest.TestCase):
    def test_valid_golden_table_preserves_decimal_values(self) -> None:
        table, _ = load_golden()
        self.assertEqual(table.metadata.conversion_factor, Decimal("32.3465"))
        entry = table.get("99213")
        self.assertEqual(entry.rvu_work, Decimal("1.30"))
        self.assertEqual(entry.base_rate, Decimal("45.29"))
        self.assertEqual(entry.facility_rate, Decimal("61.46"))
        self.assertEqual(entry.non_facility_rate, Decimal("71.16"))

    def test_each_stored_rate_field_mismatch_is_isolated(self) -> None:
        for field_name in ("base_rate", "facility_rate", "non_facility_rate"):
            with self.subTest(field_name=field_name):
                payload, _ = _split_gpci(_golden_payload())
                current = Decimal(payload["rates"]["99213"][field_name])
                payload["rates"]["99213"][field_name] = format(
                    current + Decimal("0.01"), "f"
                )
                with self.assertRaises(RateRegistryError) as ctx:
                    RateTable.from_dict(payload)
                message = str(ctx.exception)
                self.assertIn("99213", message)
                self.assertIn(field_name, message)

    def test_component_change_without_rate_update_is_rejected(self) -> None:
        payload, _ = _split_gpci(_golden_payload())
        payload["rates"]["99213"]["rvu_pe_facility"] = "0.99"
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(payload)

    def test_conversion_factor_mismatch_is_rejected(self) -> None:
        payload, _ = _split_gpci(_golden_payload())
        payload["metadata"]["conversion_factor"] = "32.0000"
        with self.assertRaises(RateRegistryError):
            RateTable.from_dict(payload)


class GoldenVarianceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.table, self.gpci_registry = load_golden()
        self.entry = self.table.get("99213")
        self.gpci = self.gpci_registry.get("RA3", require_verified=False)

    def _expected_benchmark(self, is_facility: bool) -> Decimal:
        pe_rvu = (
            self.entry.rvu_pe_facility if is_facility else self.entry.rvu_pe_non_facility
        )
        core = (
            self.entry.rvu_work * self.gpci.gpci_work
            + pe_rvu * self.gpci.gpci_pe
            + self.entry.rvu_mp * self.gpci.gpci_mp
        )
        return (core * self.table.metadata.conversion_factor).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

    def test_benchmark_uses_exact_per_component_formula(self) -> None:
        for is_facility in (False, True):
            with self.subTest(is_facility=is_facility):
                result = evaluate_rate_variance(
                    rate_table=self.table,
                    gpci_registry=self.gpci_registry,
                    code="99213",
                    actual_amount=Decimal("100.00"),
                    rating_area="RA3",
                    is_facility=is_facility,
                    require_verified_gpci=False,
                )
                self.assertEqual(result.benchmark_amount, self._expected_benchmark(is_facility))
                self.assertEqual(result.gpci_status, "unverified")
                self.assertIn("unverified", result.benchmark_source)

    def test_exact_threshold_boundaries(self) -> None:
        cases = {
            "0.1499": "PASS",
            "0.1500": "POTENTIAL_AUDIT",
            "0.4000": "POTENTIAL_AUDIT",
            "0.4001": "CRITICAL_VARIANCE",
        }
        for ratio, expected_flag in cases.items():
            with self.subTest(ratio=ratio):
                actual = Decimal("100.00") * (Decimal("1") + Decimal(ratio))
                result = evaluate_benchmark_source(
                    actual_amount=actual, benchmark_amount=Decimal("100.00")
                )
                self.assertEqual(result.flag, expected_flag)

    def test_non_positive_benchmark_is_unable_to_assess(self) -> None:
        for benchmark in (Decimal("0.00"), Decimal("-5.00")):
            with self.subTest(benchmark=benchmark):
                result = evaluate_benchmark_source(
                    actual_amount=Decimal("10.00"), benchmark_amount=benchmark
                )
                self.assertEqual(result.flag, UNABLE_TO_ASSESS)
                self.assertIsNone(result.variance_ratio)
                self.assertIsNone(result.variance_amount)

    def test_unverified_gpci_raises_by_default(self) -> None:
        with self.assertRaises(UnverifiedGpciError):
            evaluate_rate_variance(
                rate_table=self.table,
                gpci_registry=self.gpci_registry,
                code="99213",
                actual_amount=Decimal("100.00"),
                rating_area="RA3",
            )

    def test_missing_rate_is_unable_to_assess(self) -> None:
        result = evaluate_rate_variance(
            rate_table=self.table,
            gpci_registry=self.gpci_registry,
            code="00000",
            actual_amount=Decimal("100.00"),
            rating_area="RA3",
            require_verified_gpci=False,
        )
        self.assertEqual(result.flag, UNABLE_TO_ASSESS)
        self.assertIsNone(result.benchmark_amount)
        self.assertIsNone(result.variance_ratio)


def evaluate_benchmark_source(*, actual_amount: Decimal, benchmark_amount: Decimal):
    return evaluate_benchmark_variance(
        actual_amount=actual_amount,
        benchmark_amount=benchmark_amount,
        benchmark_source="golden-fixture",
    )


if __name__ == "__main__":
    unittest.main()
