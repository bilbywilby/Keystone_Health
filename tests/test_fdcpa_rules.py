"""Tests for Reg F validation-notice and dispute-window rules."""

from __future__ import annotations

import json
import unittest
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from src.audit_engine import AuditEngine, ClaimRecord, ClaimStatus
from src.audit_types import CollectorType
from src.fdcpa_rules import (
    DisputeWindowRule,
    RegFValidationRule,
    ValidationNotice,
    add_business_days,
    audit_validation_notice,
    evaluate_dispute_window,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def load_fixture(name: str) -> ValidationNotice:
    payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return ValidationNotice.from_dict(payload)


@dataclass(frozen=True)
class _NoticeClaimRecord(ClaimRecord):
    validation_notice: ValidationNotice | None = None


def _claim(**overrides: object) -> _NoticeClaimRecord:
    values: dict[str, object] = {
        "claim_id": "CLM-FDCPA-001",
        "service_date": date(2025, 3, 1),
        "audit_date": date(2026, 12, 13),
        "billed_amount": Decimal("101.20"),
        "paid_amount": Decimal("80.96"),
        "patient_responsibility": Decimal("20.24"),
        "mpfs_base_rate": Decimal("100.00"),
        "rating_area": "RA3",
        "collector_type": CollectorType.THIRD_PARTY,
    }
    values.update(overrides)
    return _NoticeClaimRecord(**values)  # type: ignore[arg-type]


class RegFNoticeTests(unittest.TestCase):
    def test_valid_fixture_has_no_findings(self) -> None:
        result = audit_validation_notice(load_fixture("valid_reg_f_notice.json"))
        self.assertTrue(result.applied)
        self.assertTrue(result.passed)
        self.assertEqual(result.violations, ())
        self.assertEqual(result.warnings, ())

    def test_missing_disclosure_flags_specific_rules(self) -> None:
        result = audit_validation_notice(
            load_fixture("missing_disclosure_notice.json")
        )
        rule_ids = {item.rule_id for item in result.violations}
        self.assertIn("REGF-ORIGINAL-CREDITOR", rule_ids)
        self.assertIn("REGF-VERIFICATION-RIGHT", rule_ids)
        self.assertIn("REGF-ORIGINAL-CREDITOR-RIGHT", rule_ids)

    def test_itemization_reconciliation_mismatch(self) -> None:
        notice = ValidationNotice(
            collector_name="C",
            collector_address="A",
            consumer_name="N",
            consumer_address="B",
            current_creditor_name="Creditor",
            current_creditor_is_original=True,
            amount=Decimal("100.00"),
            itemization_date=date(2026, 1, 1),
            itemization_anchor="last_statement",
            post_itemization_interest=Decimal("0"),
            post_itemization_fees=Decimal("0"),
            post_itemization_payments=Decimal("0"),
            post_itemization_credits=Decimal("0"),
            current_balance=Decimal("99.00"),
            has_mini_miranda=True,
            has_validation_info_address=True,
            has_30_day_assumed_valid=True,
            has_verification_right=True,
            has_original_creditor_right=True,
        )
        rule_ids = {v.rule_id for v in audit_validation_notice(notice).violations}
        self.assertIn("REGF-ITEMIZATION-RECONCILIATION", rule_ids)

    def test_missing_itemization_table(self) -> None:
        notice = ValidationNotice(amount=Decimal("10.00"), itemization_date=date(2026, 1, 1))
        rule_ids = {v.rule_id for v in audit_validation_notice(notice).violations}
        self.assertIn("REGF-ITEMIZATION-TABLE", rule_ids)

    def test_ambiguous_anchor_is_a_warning(self) -> None:
        notice = ValidationNotice(itemization_date=date(2026, 1, 1))
        result = audit_validation_notice(notice)
        self.assertIn(
            "REGF-ITEMIZATION-ANCHOR-AMBIGUOUS",
            {item.rule_id for item in result.warnings},
        )
        self.assertNotIn(
            "REGF-ITEMIZATION-ANCHOR",
            {item.rule_id for item in result.violations},
        )

    def test_invalid_anchor_is_a_violation(self) -> None:
        notice = ValidationNotice(
            itemization_date=date(2026, 1, 1), itemization_anchor="statement"
        )
        rule_ids = {v.rule_id for v in audit_validation_notice(notice).violations}
        self.assertIn("REGF-ITEMIZATION-ANCHOR", rule_ids)

    def test_cfpb_reference_and_prompts_are_warnings_only(self) -> None:
        notice = ValidationNotice(
            has_cfpb_reference=False, has_response_prompts=False
        )
        result = audit_validation_notice(notice)
        warning_ids = {item.rule_id for item in result.warnings}
        self.assertIn("REGF-CFPB-REFERENCE", warning_ids)
        self.assertIn("REGF-RESPONSE-PROMPTS", warning_ids)
        self.assertNotIn("REGF-CFPB-REFERENCE", {v.rule_id for v in result.violations})

    def test_overshadowing_is_critical(self) -> None:
        notice = ValidationNotice(overshadowing_language="Pay the full balance immediately.")
        result = audit_validation_notice(notice)
        oversight = [v for v in result.violations if v.rule_id == "REGF-OVERSHADOWING"]
        self.assertEqual(len(oversight), 1)
        self.assertEqual(oversight[0].severity, "CRITICAL")

    def test_track_b_is_skipped(self) -> None:
        notice = ValidationNotice(collector_type=CollectorType.FIRST_PARTY)
        result = audit_validation_notice(notice)
        self.assertFalse(result.applied)
        self.assertEqual(result.violations, ())
        self.assertEqual(result.warnings, ())


class DisputeWindowTests(unittest.TestCase):
    def test_receipt_date_anchor(self) -> None:
        result = evaluate_dispute_window(load_fixture("valid_reg_f_notice.json"))
        self.assertEqual(result.basis, "receipt_date")
        self.assertEqual(result.window_end, date(2026, 12, 5))

    def test_presumed_receipt_uses_five_business_days(self) -> None:
        notice = ValidationNotice(notice_date=date(2026, 1, 1))
        result = evaluate_dispute_window(notice)
        self.assertEqual(result.basis, "presumed_receipt_5_business_days")
        self.assertEqual(result.presumed_receipt_date, date(2026, 1, 8))
        self.assertEqual(result.window_end, date(2026, 2, 7))
        self.assertTrue(result.warnings)

    def test_no_dates_warns_without_guessing(self) -> None:
        result = evaluate_dispute_window(ValidationNotice())
        self.assertIsNone(result.window_end)
        self.assertIsNone(result.basis)
        self.assertTrue(result.warnings)

    def test_expired_window_fixture_has_no_cease_state(self) -> None:
        result = evaluate_dispute_window(load_fixture("expired_window_notice.json"))
        self.assertEqual(result.window_end, date(2026, 1, 31))
        self.assertFalse(result.cease_collection_active)
        self.assertEqual(result.collection_breaches, ())

    def test_breach_fixture_reports_each_collection_date(self) -> None:
        result = evaluate_dispute_window(
            load_fixture("cease_collection_breach_notice.json")
        )
        self.assertEqual(
            result.collection_breaches, (date(2026, 1, 25), date(2026, 2, 10))
        )
        self.assertEqual(len(result.violations), 2)
        self.assertTrue(
            all(v.rule_id == "FDCPA-CEASE-COLLECTION" for v in result.violations)
        )
        self.assertFalse(result.cease_collection_active)

    def test_cease_state_stays_active_until_verification(self) -> None:
        notice = ValidationNotice(
            receipt_date=date(2026, 1, 1),
            written_dispute_date=date(2026, 1, 20),
            collection_activity_dates=(date(2026, 1, 25),),
        )
        result = evaluate_dispute_window(notice)
        self.assertTrue(result.cease_collection_active)
        self.assertEqual(result.collection_breaches, (date(2026, 1, 25),))

    def test_activity_after_verification_or_before_dispute_is_not_a_breach(self) -> None:
        notice = ValidationNotice(
            receipt_date=date(2026, 1, 1),
            written_dispute_date=date(2026, 1, 20),
            verification_mailed_date=date(2026, 2, 15),
            collection_activity_dates=(date(2026, 1, 10), date(2026, 2, 20)),
        )
        self.assertEqual(evaluate_dispute_window(notice).collection_breaches, ())

    def test_add_business_days_skips_weekends(self) -> None:
        friday = date(2026, 1, 2)
        self.assertEqual(add_business_days(friday, 1), date(2026, 1, 5))
        self.assertEqual(add_business_days(friday, 5), date(2026, 1, 9))
        with self.assertRaises(ValueError):
            add_business_days(friday, -1)


class EngineIntegrationTests(unittest.TestCase):
    def test_track_a_engine_flags_notice_violation(self) -> None:
        record = _claim(
            validation_notice=load_fixture("missing_disclosure_notice.json")
        )
        result = AuditEngine(
            rules=[RegFValidationRule(), DisputeWindowRule()]
        ).audit(record)
        self.assertEqual(result.status, ClaimStatus.FLAGGED)
        self.assertTrue(result.violations)

    def test_track_b_engine_skips_reg_f_rules(self) -> None:
        record = _claim(
            collector_type=CollectorType.FIRST_PARTY,
            validation_notice=load_fixture("missing_disclosure_notice.json"),
        )
        result = AuditEngine(
            rules=[RegFValidationRule(), DisputeWindowRule()]
        ).audit(record)
        self.assertEqual(result.violations, [])
        self.assertEqual(result.status, ClaimStatus.PASS)

    def test_dispute_rule_flags_collection_breach(self) -> None:
        record = _claim(
            validation_notice=load_fixture("cease_collection_breach_notice.json")
        )
        result = AuditEngine(rules=[DisputeWindowRule()]).audit(record)
        self.assertEqual(result.status, ClaimStatus.FLAGGED)
        self.assertEqual(
            [v.rule_id for v in result.violations], ["FDCPA-CEASE-COLLECTION"]
        )


if __name__ == "__main__":
    unittest.main()
