import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.gfe_variance import (  # noqa: E402
    ClaimLine,
    EstimateLine,
    VarianceStatus,
    build_dispute_line_inputs,
    compute_gfe_variance,
    to_decimal_cents,
)


class TestGfeVarianceEngine(unittest.TestCase):
    def test_rejects_float_and_bool(self) -> None:
        with self.assertRaises(TypeError):
            to_decimal_cents(12.34)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            to_decimal_cents(True)  # type: ignore[arg-type]

    def test_round_half_up_exactness(self) -> None:
        # 0.005 rounds up to 0.01 under ROUND_HALF_UP (unlike bankers rounding)
        self.assertEqual(to_decimal_cents("0.005"), Decimal("0.01"))
        self.assertEqual(to_decimal_cents("1.005"), Decimal("1.01"))

    def test_per_provider_ppdr_threshold_not_pooled(self) -> None:
        estimates = [
            EstimateLine("1111111111", "99214", Decimal("1"), Decimal("200.00")),
            EstimateLine("2222222222", "99214", Decimal("1"), Decimal("200.00")),
        ]
        claims = [
            ClaimLine("1111111111", "99214", Decimal("1"), Decimal("450.00"), line_id="L1"),
            ClaimLine("2222222222", "99214", Decimal("1"), Decimal("450.00"), line_id="L2"),
        ]
        # Each provider is $250 over (< $400), even though combined is $500.
        report = compute_gfe_variance(estimates, claims)
        self.assertEqual(report.variance_total, Decimal("500.00"))
        self.assertEqual(report.ppdr_eligible_providers, ())
        self.assertFalse(report.by_provider["1111111111"].ppdr_eligible)
        self.assertFalse(report.by_provider["2222222222"].ppdr_eligible)

    def test_unexpected_and_omitted_lines_and_modifiers(self) -> None:
        estimates = [
            EstimateLine("1234567890", "27447", Decimal("1"), Decimal("1000.00"), modifiers=("RT",)),
            EstimateLine("1234567890", "80053", Decimal("1"), Decimal("120.00")),
        ]
        claims = [
            ClaimLine("1234567890", "27447", Decimal("1"), Decimal("1450.00"), modifiers=("RT",), line_id="C1"),
            ClaimLine("1234567890", "36415", Decimal("1"), Decimal("75.00"), line_id="C2"),
        ]
        report = compute_gfe_variance(estimates, claims)
        self.assertEqual(report.ppdr_eligible_providers, ("1234567890",))

        statuses = {lv.code: lv.status for lv in report.lines}
        self.assertEqual(statuses["27447"], VarianceStatus.OVER_ESTIMATE)
        self.assertEqual(statuses["36415"], VarianceStatus.UNEXPECTED_CLAIM_LINE)
        self.assertEqual(statuses["80053"], VarianceStatus.OMITTED_GFE_LINE)

        dispute_rows = build_dispute_line_inputs(report)
        self.assertEqual(len(dispute_rows), 3)
        self.assertTrue(all(row["ppdr_eligible"] for row in dispute_rows))

    def test_percentage_variance_rounding(self) -> None:
        estimates = [EstimateLine("1234567890", "99213", Decimal("1"), Decimal("300.00"))]
        claims = [ClaimLine("1234567890", "99213", Decimal("1"), Decimal("301.00"))]
        report = compute_gfe_variance(estimates, claims)
        # 1 / 300 * 100 = 0.3333... -> 0.33
        self.assertEqual(report.lines[0].variance_pct, Decimal("0.33"))


if __name__ == "__main__":
    unittest.main()
