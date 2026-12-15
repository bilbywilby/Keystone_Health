"""Tests for pure subsidy/FMV/variance math helpers."""

from __future__ import annotations

import unittest
from decimal import Decimal

from src.subsidy_fmv_math import (
    ARPA_CAP_RATE,
    ClaimVarianceResult,
    ResilienceAuditResult,
    SubsidyAuditResult,
    audit_claim_variance,
    build_advocacy_forensic_summary,
    calculate_fpl_subsidy,
    check_allowed_amount_resilience,
    fpl_applicable_percentage,
    fpl_threshold,
    serialize_result,
)


class TestFPLThreshold(unittest.TestCase):
    def test_household_1_base(self) -> None:
        self.assertEqual(fpl_threshold(1), Decimal("15650"))

    def test_household_4(self) -> None:
        # 15650 + 3*5500 = 32150
        self.assertEqual(fpl_threshold(4), Decimal("32150"))

    def test_invalid_household(self) -> None:
        with self.assertRaises(ValueError):
            fpl_threshold(0)


class TestApplicablePercentage(unittest.TestCase):
    def test_standard_cliff_above_400(self) -> None:
        self.assertEqual(fpl_applicable_percentage(Decimal("410"), enhanced_credits_active=False), Decimal("1.0000"))

    def test_enhanced_cap_above_400(self) -> None:
        self.assertEqual(fpl_applicable_percentage(Decimal("410"), enhanced_credits_active=True), ARPA_CAP_RATE)

    def test_standard_150_reference_value(self) -> None:
        # Standard (non-enhanced) reference bracket used by this module.
        self.assertEqual(fpl_applicable_percentage(Decimal("150"), enhanced_credits_active=False), Decimal("0.0200"))

    def test_enhanced_150_is_zero(self) -> None:
        self.assertEqual(fpl_applicable_percentage(Decimal("150"), enhanced_credits_active=True), Decimal("0.0000"))


class TestSubsidyCalculation(unittest.TestCase):
    def test_cliff_zero_subsidy_when_not_enhanced(self) -> None:
        # HH2 threshold = 21150; 410% of that
        income = (Decimal("21150") * Decimal("4.10")).quantize(Decimal("0.01"))
        result = calculate_fpl_subsidy(income, 2, "1200.00", enhanced_credits_active=False)
        self.assertIsInstance(result, SubsidyAuditResult)
        self.assertTrue(result.is_above_400_cliff)
        self.assertEqual(result.monthly_subsidy, Decimal("0.00"))
        self.assertEqual(result.monthly_capped_premium, Decimal("1200.00"))

    def test_enhanced_credit_caps_above_400(self) -> None:
        income = (Decimal("21150") * Decimal("4.10")).quantize(Decimal("0.01"))
        result = calculate_fpl_subsidy(income, 2, "1200.00", enhanced_credits_active=True)
        self.assertTrue(result.is_above_400_cliff)
        self.assertEqual(result.applicable_percentage, ARPA_CAP_RATE)
        self.assertGreater(result.monthly_subsidy, Decimal("0.00"))

    def test_negative_income_rejected(self) -> None:
        with self.assertRaises(ValueError):
            calculate_fpl_subsidy(-1, 1, "500.00")

    def test_result_is_quantized(self) -> None:
        result = calculate_fpl_subsidy("31300", 1, "650.00", enhanced_credits_active=False)
        self.assertEqual(result.annual_income, Decimal("31300.00"))
        self.assertEqual(result.monthly_benchmark_premium, Decimal("650.00"))


class TestResilience(unittest.TestCase):
    def test_resilient_under_125pct(self) -> None:
        result = check_allowed_amount_resilience("99214", "120.00", "100.00", "1.00")
        self.assertEqual(result.status, "RESILIENT")
        self.assertEqual(result.resilience_score, Decimal("100.00"))
        self.assertIsInstance(result, ResilienceAuditResult)

    def test_critical_exposure_at_or_above_300pct(self) -> None:
        result = check_allowed_amount_resilience("72148", "1200.00", "350.00", "1.00")
        self.assertEqual(result.status, "CRITICAL_EXPOSURE")
        self.assertEqual(result.resilience_score, Decimal("0.00"))

    def test_invalid_benchmark(self) -> None:
        with self.assertRaises(ValueError):
            check_allowed_amount_resilience("99214", "100.00", "0", "1.00")


class TestClaimVariance(unittest.TestCase):
    def test_pass_under_15pct(self) -> None:
        result = audit_claim_variance("140.00", "100.00", "1.25")
        self.assertEqual(result.risk_level, "PASS")
        self.assertEqual(result.fair_market_value, Decimal("125.00"))
        self.assertEqual(result.variance_pct, Decimal("12.00"))

    def test_critical_over_40pct(self) -> None:
        result = audit_claim_variance("450.00", "100.00", "1.25", allowed_amount="125.00", plan_paid="100.00", actual_patient_resp="350.00")
        self.assertEqual(result.risk_level, "CRITICAL_OVERCHARGE")
        self.assertGreater(result.balance_billing_excess, Decimal("0.00"))
        self.assertIsInstance(result, ClaimVarianceResult)

    def test_expected_patient_resp_components(self) -> None:
        # allowed 200, deductible remaining 50, coinsurance 20%, copay 10
        # ded_applied=50, post_ded=150, expected = 50 + 150*0.2 + 10 = 90
        result = audit_claim_variance("200.00", "100.00", "2.00", allowed_amount="200.00", remaining_deductible="50.00", coinsurance_rate="0.20", copay="10.00", actual_patient_resp="90.00")
        self.assertEqual(result.expected_patient_resp, Decimal("90.00"))
        self.assertEqual(result.balance_billing_excess, Decimal("0.00"))

    def test_negative_billed_rejected(self) -> None:
        with self.assertRaises(ValueError):
            audit_claim_variance("-1", "100.00", "1.25")

    def test_serialize_decimal(self) -> None:
        result = audit_claim_variance("140.00", "100.00", "1.25")
        payload = serialize_result(result)
        self.assertIsInstance(payload, dict)
        self.assertEqual(payload["risk_level"], "PASS")
        self.assertEqual(payload["fair_market_value"], "125.00")


class TestSummaryBuilder(unittest.TestCase):
    def test_build_advocacy_forensic_summary_shape(self) -> None:
        summary = build_advocacy_forensic_summary()
        self.assertEqual(summary["schema_version"], "1.0")
        self.assertIn("fpl_subsidy_examples", summary)
        self.assertIn("resilience_examples", summary)
        self.assertIn("claim_variance_examples", summary)
        # spot-check known values from the reference examples
        cliff = summary["fpl_subsidy_examples"]["hh2_410pct_standard_cliff"]
        self.assertTrue(cliff["is_above_400_cliff"])
        self.assertEqual(cliff["monthly_subsidy"], "0.00")
        enhanced = summary["fpl_subsidy_examples"]["hh2_410pct_enhanced_cap"]
        self.assertEqual(enhanced["applicable_percentage"], "0.0850")
        crit = summary["resilience_examples"]["cpt_72148_critical"]
        self.assertEqual(crit["status"], "CRITICAL_EXPOSURE")
        over = summary["claim_variance_examples"]["overcharge_with_balance_bill"]
        self.assertEqual(over["risk_level"], "CRITICAL_OVERCHARGE")
