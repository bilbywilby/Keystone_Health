"""Tests for CARC classification and adjustment consistency checks."""

from __future__ import annotations

import unittest
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from src.audit_engine import AuditEngine, ClaimRecord, ClaimStatus
from src.audit_types import NetworkStatus
from src.carc_rules import (
    CARC_DEFINITIONS,
    CarcAdjustment,
    CarcCategory,
    CarcConsistencyRule,
    audit_carc_adjustments,
    classify_carc,
)


class CarcClassificationTests(unittest.TestCase):
    def test_known_codes_and_categories(self) -> None:
        self.assertEqual(
            classify_carc(" 2 ").category, CarcCategory.PATIENT_COST_SHARING
        )
        self.assertEqual(classify_carc("97").category, CarcCategory.BUNDLING)
        self.assertEqual(classify_carc("204").category, CarcCategory.COVERAGE)

    def test_unknown_code_returns_none(self) -> None:
        self.assertIsNone(classify_carc("ZZZ"))
        self.assertIsNone(classify_carc(""))

    def test_definitions_are_normalized(self) -> None:
        for code, definition in CARC_DEFINITIONS.items():
            self.assertEqual(code, definition.code)
            self.assertTrue(definition.description)


class CarcAdjustmentValidationTests(unittest.TestCase):
    def test_normalizes_code_group_and_amount(self) -> None:
        adjustment = CarcAdjustment(" 2 ", "10.005", group_code=" pr ")
        self.assertEqual(adjustment.code, "2")
        self.assertEqual(adjustment.group_code, "PR")
        self.assertEqual(adjustment.amount, Decimal("10.01"))

    def test_rejects_bad_inputs(self) -> None:
        cases = [
            {"code": "", "amount": Decimal("1.00")},
            {"code": "2", "amount": Decimal("-1.00")},
            {"code": "2", "amount": True},
            {"code": "2", "amount": Decimal("1.00"), "group_code": "XX"},
            {"code": "2", "amount": Decimal("1.00"), "line_index": 0},
        ]
        for kwargs in cases:
            with self.subTest(kwargs):
                with self.assertRaises(ValueError):
                    CarcAdjustment(**kwargs)  # type: ignore[arg-type]


class CarcAuditTests(unittest.TestCase):
    def test_unknown_code_is_warning(self) -> None:
        result = audit_carc_adjustments([CarcAdjustment("ZZZ", "1.00")])
        self.assertTrue(result.passed)
        self.assertIn("CARC-UNKNOWN-CODE", {w.rule_id for w in result.warnings})

    def test_pr_group_with_denial_code_warns(self) -> None:
        result = audit_carc_adjustments(
            [CarcAdjustment("97", "10.00", group_code="PR")]
        )
        self.assertIn("CARC-PR-NONCOSTSHARING", {w.rule_id for w in result.warnings})

    def test_co_group_with_cost_sharing_warns(self) -> None:
        result = audit_carc_adjustments(
            [CarcAdjustment("2", "10.00", group_code="CO")]
        )
        self.assertIn("CARC-CO-COSTSHARING", {w.rule_id for w in result.warnings})

    def test_patient_responsibility_exceeds_allowed(self) -> None:
        result = audit_carc_adjustments(
            [
                CarcAdjustment("1", "60.00", group_code="PR"),
                CarcAdjustment("2", "50.00", group_code="PR"),
            ],
            allowed_amount=Decimal("100.00"),
        )
        self.assertIn(
            "CARC-PATIENT-RESPONSIBILITY-EXCEEDS-ALLOWED",
            {v.rule_id for v in result.violations},
        )

    def test_sb1071_cap_boundary(self) -> None:
        over = audit_carc_adjustments(
            [CarcAdjustment("2", "40.02", group_code="PR")],
            allowed_amount=Decimal("200.00"),
            outpatient_post_deductible=True,
        )
        at_cap = audit_carc_adjustments(
            [CarcAdjustment("2", "40.00", group_code="PR")],
            allowed_amount=Decimal("200.00"),
            outpatient_post_deductible=True,
        )
        not_outpatient = audit_carc_adjustments(
            [CarcAdjustment("2", "40.02", group_code="PR")],
            allowed_amount=Decimal("200.00"),
        )
        self.assertIn(
            "CARC-SB1071-COINSURANCE-CAP", {v.rule_id for v in over.violations}
        )
        self.assertNotIn(
            "CARC-SB1071-COINSURANCE-CAP", {v.rule_id for v in at_cap.violations}
        )
        self.assertNotIn(
            "CARC-SB1071-COINSURANCE-CAP",
            {v.rule_id for v in not_outpatient.violations},
        )

    def test_nsa_protected_pr_is_critical(self) -> None:
        result = audit_carc_adjustments(
            [CarcAdjustment("1", "25.00", group_code="PR")], nsa_protected=True
        )
        found = [
            v for v in result.violations if v.rule_id == "CARC-NSA-BALANCE-BILLING"
        ]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "CRITICAL")

    def test_nsa_unprotected_pr_is_not_flagged(self) -> None:
        result = audit_carc_adjustments(
            [CarcAdjustment("1", "25.00", group_code="PR")], nsa_protected=False
        )
        self.assertNotIn(
            "CARC-NSA-BALANCE-BILLING", {v.rule_id for v in result.violations}
        )

    def test_bundling_without_ncci_reference_warns(self) -> None:
        without = audit_carc_adjustments([CarcAdjustment("97", "10.00")])
        with_edit = audit_carc_adjustments(
            [CarcAdjustment("97", "10.00")], ncci_edit_active=True
        )
        self.assertIn(
            "CARC-BUNDLING-WITHOUT-NCCI", {w.rule_id for w in without.warnings}
        )
        self.assertNotIn(
            "CARC-BUNDLING-WITHOUT-NCCI", {w.rule_id for w in with_edit.warnings}
        )

    def test_duplicate_adjustment_warns(self) -> None:
        adjustment = CarcAdjustment("2", "10.00", group_code="PR")
        result = audit_carc_adjustments([adjustment, adjustment])
        self.assertIn(
            "CARC-DUPLICATE-ADJUSTMENT", {w.rule_id for w in result.warnings}
        )


@dataclass(frozen=True)
class _CarcClaimRecord(ClaimRecord):
    carc_adjustments: tuple[CarcAdjustment, ...] = ()
    allowed_amount: Decimal | None = None
    is_outpatient_service: bool = False
    ncci_edit_active: bool = False


def _claim(**overrides: object) -> _CarcClaimRecord:
    values: dict[str, object] = {
        "claim_id": "CLM-CARC-001",
        "service_date": date(2025, 3, 1),
        "audit_date": date(2026, 12, 13),
        "billed_amount": Decimal("101.20"),
        "paid_amount": Decimal("80.96"),
        "patient_responsibility": Decimal("20.24"),
        "mpfs_base_rate": Decimal("100.00"),
        "rating_area": "RA3",
        "network_status": NetworkStatus.IN_NETWORK,
    }
    values.update(overrides)
    return _CarcClaimRecord(**values)  # type: ignore[arg-type]


class EngineIntegrationTests(unittest.TestCase):
    def test_engine_flags_nsa_balance_billing(self) -> None:
        record = _claim(
            network_status=NetworkStatus.OUT_OF_NETWORK,
            is_emergency_service=True,
            carc_adjustments=(
                CarcAdjustment("1", "10.00", group_code="PR"),
            ),
        )
        result = AuditEngine(rules=[CarcConsistencyRule()]).audit(record)
        self.assertEqual(result.status, ClaimStatus.FLAGGED)
        self.assertEqual(
            [v.rule_id for v in result.violations],
            ["CARC-NSA-BALANCE-BILLING"],
        )

    def test_engine_skips_without_adjustments(self) -> None:
        result = AuditEngine(rules=[CarcConsistencyRule()]).audit(_claim())
        self.assertEqual(result.violations, [])
        self.assertEqual(result.status, ClaimStatus.PASS)


if __name__ == "__main__":
    unittest.main()
