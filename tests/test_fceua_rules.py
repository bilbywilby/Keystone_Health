"""Tests for first-party FCEUA rules and boundary-date handling."""

from __future__ import annotations

import unittest
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from src.audit_engine import AuditEngine, ClaimRecord, ClaimStatus
from src.audit_types import CollectorType, add_years_clamped
from src.fceua_rules import (
    FCEUACreditorRule,
    FirstPartyCollectionRecord,
    audit_first_party_collection,
)
from src.fdcpa_rules import ValidationNotice, add_business_days, evaluate_dispute_window


def make_record(**overrides: object) -> FirstPartyCollectionRecord:
    values: dict[str, object] = {
        "creditor_name": "Keystone Regional Health",
        "amount_stated": Decimal("1100.00"),
        "amount_supported": Decimal("1100.00"),
        "interest_or_fees_charged": Decimal("10.00"),
        "interest_or_fees_authorized": Decimal("10.00"),
        "debt_status_represented": "delinquent",
        "debt_status_actual": "delinquent",
        "threatened_action": None,
        "threatened_action_is_permitted": True,
        "is_nonprofit_hospital": False,
        "eca_initiated": False,
        "eca_notice_provided": True,
        "collector_type": CollectorType.FIRST_PARTY,
    }
    values.update(overrides)
    return FirstPartyCollectionRecord(**values)  # type: ignore[arg-type]


@dataclass(frozen=True)
class _FirstPartyClaimRecord(ClaimRecord):
    first_party_record: FirstPartyCollectionRecord | None = None


def _claim(**overrides: object) -> _FirstPartyClaimRecord:
    values: dict[str, object] = {
        "claim_id": "CLM-FCEUA-001",
        "service_date": date(2025, 3, 1),
        "audit_date": date(2026, 12, 13),
        "billed_amount": Decimal("101.20"),
        "paid_amount": Decimal("80.96"),
        "patient_responsibility": Decimal("20.24"),
        "mpfs_base_rate": Decimal("100.00"),
        "rating_area": "RA3",
        "collector_type": CollectorType.FIRST_PARTY,
    }
    values.update(overrides)
    return _FirstPartyClaimRecord(**values)  # type: ignore[arg-type]


class FceuaRuleTests(unittest.TestCase):
    def test_clean_record_passes(self) -> None:
        result = audit_first_party_collection(make_record())
        self.assertTrue(result.applied)
        self.assertTrue(result.passed)
        self.assertEqual(result.violations, ())
        self.assertEqual(result.warnings, ())

    def test_amount_misrepresentation(self) -> None:
        result = audit_first_party_collection(
            make_record(amount_stated=Decimal("1200.00"))
        )
        self.assertIn(
            "FCEUA-AMOUNT-MISREPRESENTATION",
            {item.rule_id for item in result.violations},
        )

    def test_rounding_boundary_uses_half_up(self):
        # 100.005 -> 100.01 (violation); 100.004 -> 100.00 (no violation)
        flagged = make_record(
            amount_stated="100.005", amount_supported=Decimal("100.00")
        )
        within = make_record(
            amount_stated="100.004", amount_supported=Decimal("100.00")
        )
        self.assertEqual(flagged.amount_stated, Decimal("100.01"))
        self.assertEqual(within.amount_stated, Decimal("100.00"))
        self.assertIn(
            "FCEUA-AMOUNT-MISREPRESENTATION",
            {v.rule_id for v in audit_first_party_collection(flagged).violations},
        )
        self.assertNotIn(
            "FCEUA-AMOUNT-MISREPRESENTATION",
            {v.rule_id for v in audit_first_party_collection(within).violations},
        )

    def test_unauthorized_interest_or_fees(self) -> None:
        result = audit_first_party_collection(
            make_record(
                interest_or_fees_charged=Decimal("50.00"),
                interest_or_fees_authorized=Decimal("10.00"),
            )
        )
        self.assertIn(
            "FCEUA-UNAUTHORIZED-CHARGES",
            {item.rule_id for item in result.violations},
        )

    def test_false_debt_status(self) -> None:
        result = audit_first_party_collection(
            make_record(
                debt_status_represented="charged_off",
                debt_status_actual="paid_in_full",
            )
        )
        self.assertIn(
            "FCEUA-FALSE-STATUS", {item.rule_id for item in result.violations}
        )

    def test_impermissible_threatened_action(self) -> None:
        result = audit_first_party_collection(
            make_record(
                threatened_action="wage garnishment",
                threatened_action_is_permitted=False,
            )
        )
        self.assertIn(
            "FCEUA-THREATENED-ACTION",
            {item.rule_id for item in result.violations},
        )

    def test_501r_eca_without_notice(self) -> None:
        result = audit_first_party_collection(
            make_record(
                is_nonprofit_hospital=True,
                eca_initiated=True,
                eca_notice_provided=False,
            )
        )
        finding = [
            item for item in result.violations if item.rule_id == "IRC-501R-ECA-NOTICE"
        ]
        self.assertEqual(len(finding), 1)
        self.assertEqual(finding[0].severity, "CRITICAL")

    def test_eca_with_notice_passes(self) -> None:
        result = audit_first_party_collection(
            make_record(
                is_nonprofit_hospital=True,
                eca_initiated=True,
                eca_notice_provided=True,
            )
        )
        self.assertEqual(result.violations, ())

    def test_track_a_is_skipped(self) -> None:
        result = audit_first_party_collection(
            make_record(collector_type=CollectorType.THIRD_PARTY)
        )
        self.assertFalse(result.applied)
        self.assertEqual(result.violations, ())


class EngineIntegrationTests(unittest.TestCase):
    def test_first_party_engine_flags_fceua_violation(self) -> None:
        record = _claim(
            first_party_record=make_record(amount_stated=Decimal("1200.00"))
        )
        result = AuditEngine(rules=[FCEUACreditorRule()]).audit(record)
        self.assertEqual(result.status, ClaimStatus.FLAGGED)
        self.assertEqual(
            [v.rule_id for v in result.violations],
            ["FCEUA-AMOUNT-MISREPRESENTATION"],
        )

    def test_third_party_engine_skips_fceua(self) -> None:
        record = _claim(
            collector_type=CollectorType.THIRD_PARTY,
            first_party_record=make_record(amount_stated=Decimal("1200.00")),
        )
        result = AuditEngine(rules=[FCEUACreditorRule()]).audit(record)
        self.assertEqual(result.violations, [])
        self.assertEqual(result.status, ClaimStatus.PASS)

    def test_default_engine_registers_fceua_rule_last(self) -> None:
        engine = AuditEngine()
        self.assertIsInstance(engine.rules[-1], FCEUACreditorRule)

    def test_default_engine_flags_first_party_record(self) -> None:
        record = _claim(
            first_party_record=make_record(amount_stated=Decimal("1200.00"))
        )
        result = AuditEngine().audit(record)
        self.assertEqual(result.status, ClaimStatus.FLAGGED)
        self.assertEqual(
            [v.rule_id for v in result.violations],
            ["FCEUA-AMOUNT-MISREPRESENTATION"],
        )


class BoundaryDateTests(unittest.TestCase):
    def test_leap_year_clamping(self) -> None:
        self.assertEqual(add_years_clamped(date(2024, 2, 29), 1), date(2025, 2, 28))
        self.assertEqual(add_years_clamped(date(2020, 2, 29), 4), date(2024, 2, 29))

    def test_month_end_receipt_window(self) -> None:
        result = evaluate_dispute_window(
            ValidationNotice(receipt_date=date(2026, 1, 31))
        )
        self.assertEqual(result.window_end, date(2026, 3, 2))

    def test_weekend_business_day_rollover(self) -> None:
        friday = date(2026, 1, 30)
        saturday = date(2026, 1, 31)
        self.assertEqual(add_business_days(friday, 1), date(2026, 2, 2))
        self.assertEqual(add_business_days(saturday, 5), date(2026, 2, 6))

    def test_itemization_rounding_mismatch(self) -> None:
        notice = ValidationNotice(
            amount="100.005",
            itemization_date=date(2026, 1, 1),
            itemization_anchor="last_statement",
            post_itemization_interest=Decimal("0"),
            post_itemization_fees=Decimal("0"),
            post_itemization_payments=Decimal("0"),
            post_itemization_credits=Decimal("0"),
            current_balance=Decimal("100.00"),
        )
        self.assertEqual(notice.amount, Decimal("100.01"))
        from src.fdcpa_rules import audit_validation_notice

        rule_ids = {v.rule_id for v in audit_validation_notice(notice).violations}
        self.assertIn("REGF-ITEMIZATION-RECONCILIATION", rule_ids)


if __name__ == "__main__":
    unittest.main()
