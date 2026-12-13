"""Unit tests for PA SB 1071 coinsurance and NCCI PTP rules."""

from __future__ import annotations

import datetime as dt
import unittest
from dataclasses import dataclass, field
from decimal import Decimal

from src.audit_engine import AuditEngine, AuditViolation, ClaimRecord, ClaimStatus
from src.sb1071_ncci_rules import (
    NCCIPEPEdit,
    NCCIPTPModifierRule,
    PASB1071OutpatientCoinsuranceRule,
    build_extended_rules,
)


@dataclass(frozen=True)
class ExtendedClaimRecord(ClaimRecord):
    is_outpatient_service: bool = False
    sb1071_applicable: bool | None = None
    allowed_amount: Decimal | None = None
    coinsurance_amount: Decimal | None = None
    cobilled_code_pairs: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    modifiers_applied: tuple[str, ...] = field(default_factory=tuple)


def _ext_record(**overrides: object) -> ExtendedClaimRecord:
    base: dict[str, object] = {
        "claim_id": "CLM-SB1071-NCCI-001",
        "service_date": dt.date(2026, 6, 15),
        "audit_date": dt.date(2026, 12, 13),
        "billed_amount": Decimal("101.20"),
        "paid_amount": Decimal("80.96"),
        "patient_responsibility": Decimal("20.24"),
        "mpfs_base_rate": Decimal("100.00"),
        "rating_area": "RA3",
        "modifier": Decimal("1.0"),
        "is_outpatient_service": False,
        "sb1071_applicable": None,
        "allowed_amount": None,
        "coinsurance_amount": None,
        "cobilled_code_pairs": (),
        "modifiers_applied": (),
    }
    base.update(overrides)
    return ExtendedClaimRecord(**base)  # type: ignore[arg-type]


class TestPASB1071OutpatientCoinsuranceRule(unittest.TestCase):
    def setUp(self) -> None:
        self.rule = PASB1071OutpatientCoinsuranceRule()
        self.fmv = Decimal("200.00")

    def test_exact_twenty_percent_outpatient_coinsurance_passes(self) -> None:
        record = _ext_record(
            is_outpatient_service=True,
            allowed_amount=Decimal("200.00"),
            coinsurance_amount=Decimal("40.00"),  # exact 20.00%
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))

    def test_above_twenty_percent_outpatient_coinsurance_triggers_violation(self) -> None:
        record = _ext_record(
            is_outpatient_service=True,
            allowed_amount=Decimal("200.00"),
            coinsurance_amount=Decimal("40.02"),  # 20.01% > 20.00%
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "PA_SB1071_COINSURANCE_CAP")
        self.assertEqual(violation.severity, "HIGH")


class TestNCCIPTPModifierRuleIndicators(unittest.TestCase):
    def setUp(self) -> None:
        self.edit_ind_0 = NCCIPEPEdit(
            primary_code="99214",
            secondary_code="99213",
            modifier_indicator="0",
            effective_date=dt.date(2025, 1, 1),
            deletion_date=None,
        )
        self.edit_ind_1 = NCCIPEPEdit(
            primary_code="12001",
            secondary_code="11102",
            modifier_indicator="1",
            effective_date=dt.date(2025, 1, 1),
            deletion_date=dt.date(2026, 12, 31),
        )
        self.edit_ind_9 = NCCIPEPEdit(
            primary_code="36415",
            secondary_code="80053",
            modifier_indicator="9",
            effective_date=dt.date(2025, 1, 1),
            deletion_date=None,
        )
        self.rule = NCCIPTPModifierRule(
            edits=[self.edit_ind_0, self.edit_ind_1, self.edit_ind_9]
        )
        self.fmv = Decimal("101.20")

    def test_indicator_0_flags_even_when_modifier_supplied(self) -> None:
        record = _ext_record(
            cobilled_code_pairs=(("99214", "99213"),),
            modifiers_applied=("59",),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsInstance(violation, AuditViolation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "NCCI_PTP_UNBUNDLING")
        self.assertEqual(violation.severity, "HIGH")

    def test_indicator_1_without_eligible_modifier_flags_violation(self) -> None:
        record = _ext_record(
            cobilled_code_pairs=(("12001", "11102"),),
            modifiers_applied=(),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "NCCI_PTP_UNBUNDLING")
        self.assertEqual(violation.severity, "MEDIUM")

    def test_indicator_1_with_eligible_modifier_passes(self) -> None:
        record = _ext_record(
            cobilled_code_pairs=(("12001", "11102"),),
            modifiers_applied=("XS",),
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))

    def test_indicator_1_with_ineligible_modifier_flags_violation(self) -> None:
        record = _ext_record(
            cobilled_code_pairs=(("12001", "11102"),),
            modifiers_applied=("25",),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "NCCI_PTP_UNBUNDLING")

    def test_indicator_9_is_exempt_and_passes(self) -> None:
        record = _ext_record(
            cobilled_code_pairs=(("36415", "80053"),),
            modifiers_applied=(),
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))

    def test_expired_ncci_edit_outside_deletion_date_passes(self) -> None:
        expired_edit = NCCIPEPEdit(
            primary_code="20610",
            secondary_code="20550",
            modifier_indicator="0",
            effective_date=dt.date(2020, 1, 1),
            deletion_date=dt.date(2024, 12, 31),
        )
        rule = NCCIPTPModifierRule(edits=[expired_edit])
        record = _ext_record(
            service_date=dt.date(2025, 1, 1),
            cobilled_code_pairs=(("20610", "20550"),),
        )
        self.assertIsNone(rule.evaluate(record, self.fmv))


class TestAuditEngineWiredRules(unittest.TestCase):
    def test_engine_evaluates_sb1071_and_ncci_rules_and_marks_flagged(self) -> None:
        edits = [
            NCCIPEPEdit(
                primary_code="12001",
                secondary_code="11102",
                modifier_indicator="1",
                effective_date=dt.date(2026, 1, 1),
            ),
            NCCIPEPEdit(
                primary_code="36415",
                secondary_code="80053",
                modifier_indicator="9",
                effective_date=dt.date(2026, 1, 1),
            ),
        ]
        engine = AuditEngine(ncci_edits=edits)
        record = _ext_record(
            claim_id="CLM-WIRED-001",
            is_outpatient_service=True,
            allowed_amount=Decimal("200.00"),
            coinsurance_amount=Decimal("60.00"),  # 30.00% > 20.00% cap
            cobilled_code_pairs=(("12001", "11102"), ("36415", "80053")),
            modifiers_applied=(),  # missing modifier for indicator "1" pair; indicator "9" ignored
        )
        result = engine.audit(record)
        self.assertEqual(result.status, ClaimStatus.FLAGGED)
        self.assertEqual(
            [v.rule_id for v in result.violations],
            ["PA_SB1071_COINSURANCE_CAP", "NCCI_PTP_UNBUNDLING"],
        )

    def test_custom_rule_list_is_honored_without_default_rules(self) -> None:
        engine = AuditEngine(rules=[])
        self.assertEqual(engine.rules, [])

    def test_custom_coinsurance_rate_is_forwarded(self) -> None:
        engine = AuditEngine(max_coinsurance_rate=Decimal("0.10"))
        rule = engine.rules[4]
        self.assertIsInstance(rule, PASB1071OutpatientCoinsuranceRule)
        self.assertEqual(rule.max_coinsurance_rate, Decimal("0.10"))


class HardeningTests(unittest.TestCase):
    def test_unset_applicability_falls_back_to_outpatient(self) -> None:
        rule = PASB1071OutpatientCoinsuranceRule()
        record = _ext_record(
            is_outpatient_service=True,
            sb1071_applicable=None,
            allowed_amount=Decimal("100.00"),
            coinsurance_amount=Decimal("21.00"),
        )
        self.assertIsNotNone(rule.evaluate(record, Decimal("100.00")))

    def test_coinsurance_none_falls_back_to_patient_responsibility(self) -> None:
        rule = PASB1071OutpatientCoinsuranceRule()
        record = _ext_record(
            is_outpatient_service=True,
            sb1071_applicable=True,
            allowed_amount=Decimal("100.00"),
            coinsurance_amount=None,
            patient_responsibility=Decimal("25.00"),
        )
        self.assertIsNotNone(rule.evaluate(record, Decimal("100.00")))

    def test_invalid_coinsurance_cap_is_rejected(self) -> None:
        for bad in (Decimal("-0.01"), Decimal("1.01"), "not-a-rate", True):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    PASB1071OutpatientCoinsuranceRule(
                        max_coinsurance_rate=bad  # type: ignore[arg-type]
                    )

    def test_invalid_ncci_edit_metadata_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            NCCIPEPEdit("99213", "99214", "2", dt.date(2024, 1, 1))
        with self.assertRaises(ValueError):
            NCCIPEPEdit(" ", "99214", "0", dt.date(2024, 1, 1))
        with self.assertRaises(ValueError):
            NCCIPEPEdit(
                "99213",
                "99214",
                "0",
                dt.date(2024, 1, 1),
                deletion_date=dt.date(2023, 12, 31),
            )

    def test_custom_allowed_modifiers(self) -> None:
        edit = NCCIPEPEdit("12001", "11102", "1", dt.date(2025, 1, 1))
        rule = NCCIPTPModifierRule(edits=[edit], allowed_modifiers={"95"})
        pair = (("12001", "11102"),)
        self.assertIsNone(
            rule.evaluate(
                _ext_record(cobilled_code_pairs=pair, modifiers_applied=("95",)),
                Decimal("101.20"),
            )
        )
        self.assertIsNotNone(
            rule.evaluate(
                _ext_record(cobilled_code_pairs=pair, modifiers_applied=("59",)),
                Decimal("101.20"),
            )
        )

    def test_no_cobilled_pairs_passes(self) -> None:
        rule = NCCIPTPModifierRule()
        self.assertIsNone(rule.evaluate(_ext_record(), Decimal("101.20")))

    def test_zero_allowed_amount_passes(self) -> None:
        rule = PASB1071OutpatientCoinsuranceRule()
        record = _ext_record(
            is_outpatient_service=True,
            allowed_amount=Decimal("0.00"),
            coinsurance_amount=Decimal("10.00"),
        )
        self.assertIsNone(rule.evaluate(record, Decimal("100.00")))

    def test_build_extended_rules_returns_two_rules(self) -> None:
        rules = build_extended_rules(
            ncci_edits=[NCCIPEPEdit("99213", "99214", "0", dt.date(2024, 1, 1))],
            max_coinsurance_rate=Decimal("0.15"),
            allowed_modifiers={"95"},
        )
        self.assertEqual(len(rules), 2)
        self.assertIsInstance(rules[0], PASB1071OutpatientCoinsuranceRule)
        self.assertIsInstance(rules[1], NCCIPTPModifierRule)


if __name__ == "__main__":
    unittest.main()
