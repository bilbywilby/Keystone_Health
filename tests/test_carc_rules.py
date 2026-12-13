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
    CarcContext,
    assess_strategic_carc,
    assess_strategic_carcs,
    audit_carc_adjustments,
    classify_carc,
    evaluate_compound_strategic_rules,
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


class StrategicCarcTests(unittest.TestCase):
    def test_co16_with_n115_is_high(self) -> None:
        result = assess_strategic_carc(
            CarcContext("16", group_code="CO", rarc_code="N115")
        )
        self.assertEqual(
            [finding.rule_id for finding in result.findings],
            ["CARC-STRATEGIC-HIGH"],
        )
        self.assertEqual(result.findings[0].severity, "HIGH")

    def test_oa99_has_no_defined_meaning(self) -> None:
        result = assess_strategic_carc(CarcContext("99", group_code="OA"))
        self.assertIn(
            "CARC-NO-DEFINED-MEANING",
            {finding.rule_id for finding in result.findings},
        )

    def test_pr204_without_abn_is_flagged(self) -> None:
        without = assess_strategic_carc(
            CarcContext("204", group_code="PR", abn_on_file=False)
        )
        with_abn = assess_strategic_carc(
            CarcContext("204", group_code="PR", abn_on_file=True)
        )
        self.assertIn(
            "CARC-ABN-MISSING", {finding.rule_id for finding in without.findings}
        )
        self.assertNotIn(
            "CARC-ABN-MISSING", {finding.rule_id for finding in with_abn.findings}
        )

    def test_appeal_reason_mismatch_and_generic_rarc(self) -> None:
        result = assess_strategic_carc(
            CarcContext("11", appeal_reason="Services were not medically necessary.")
        )
        self.assertIn("appeal_reason_mismatch", result.signals)
        self.assertIn(
            "CARC-STRATEGIC-CODING",
            {finding.rule_id for finding in result.findings},
        )

    def test_high_overturn_rate_adds_signal(self) -> None:
        result = assess_strategic_carc(
            CarcContext(
                "11",
                rarc_code="N130",
                overturn_rate=Decimal("0.72"),
                cpt_overturn_average=Decimal("0.41"),
            )
        )
        self.assertIn("high_overturn_rate", result.signals)
        self.assertEqual(result.score, 3)
        self.assertEqual(result.findings[0].severity, "HIGH")

    def test_non_strategic_code_is_not_flagged(self) -> None:
        result = assess_strategic_carc(
            CarcContext("2", group_code="PR", rarc_code="N115")
        )
        self.assertFalse(result.is_strategic)
        self.assertEqual(result.findings, ())

    def test_invalid_overturn_rate_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            CarcContext("11", overturn_rate=Decimal("1.2"))

    def test_batch_assessment_collects_findings(self) -> None:
        result = assess_strategic_carcs(
            [
                CarcContext("16", rarc_code="N115"),
                CarcContext("99", group_code="OA"),
            ]
        )
        self.assertEqual(
            {finding.rule_id for finding in result.violations},
            {"CARC-STRATEGIC-HIGH", "CARC-NO-DEFINED-MEANING"},
        )


class CarcEdgeCaseTests(unittest.TestCase):
    """Boundary matrix for SB 1071, NSA, NCCI, and strategic-CARC signals."""

    # --- PA SB 1071 -------------------------------------------------------
    def test_sb1071_subcent_boundary_uses_half_up(self) -> None:
        at_cap = audit_carc_adjustments(
            [CarcAdjustment("2", "20.00", group_code="PR")],
            allowed_amount=Decimal("100.01"),
            outpatient_post_deductible=True,
        )
        over_cap = audit_carc_adjustments(
            [CarcAdjustment("2", "20.01", group_code="PR")],
            allowed_amount=Decimal("100.01"),
            outpatient_post_deductible=True,
        )
        self.assertNotIn(
            "CARC-SB1071-COINSURANCE-CAP", {v.rule_id for v in at_cap.violations}
        )
        self.assertIn(
            "CARC-SB1071-COINSURANCE-CAP", {v.rule_id for v in over_cap.violations}
        )

    def test_sb1071_pre_deductible_is_not_flagged(self) -> None:
        result = audit_carc_adjustments(
            [CarcAdjustment("2", "40.02", group_code="PR")],
            allowed_amount=Decimal("200.00"),
            outpatient_post_deductible=False,
        )
        self.assertNotIn(
            "CARC-SB1071-COINSURANCE-CAP", {v.rule_id for v in result.violations}
        )

    def test_co_group_error_and_sb1071_breach_both_emitted(self) -> None:
        result = audit_carc_adjustments(
            [
                CarcAdjustment("2", "10.00", group_code="CO"),
                CarcAdjustment("2", "40.02", group_code="PR"),
            ],
            allowed_amount=Decimal("200.00"),
            outpatient_post_deductible=True,
        )
        self.assertIn("CARC-CO-COSTSHARING", {w.rule_id for w in result.warnings})
        self.assertIn(
            "CARC-SB1071-COINSURANCE-CAP", {v.rule_id for v in result.violations}
        )

    # --- No Surprises Act ------------------------------------------------
    def test_nsa_finding_is_not_duplicated_across_pr_lines(self) -> None:
        result = audit_carc_adjustments(
            [
                CarcAdjustment("1", "10.00", group_code="PR", line_index=1),
                CarcAdjustment("2", "20.00", group_code="PR", line_index=2),
            ],
            nsa_protected=True,
        )
        nsa = [v for v in result.violations if v.rule_id == "CARC-NSA-BALANCE-BILLING"]
        self.assertEqual(len(nsa), 1)

    def test_pr_exceeds_allowed_and_nsa_both_emitted(self) -> None:
        result = audit_carc_adjustments(
            [
                CarcAdjustment("1", "60.00", group_code="PR", line_index=1),
                CarcAdjustment("2", "50.00", group_code="PR", line_index=2),
            ],
            allowed_amount=Decimal("100.00"),
            nsa_protected=True,
        )
        rule_ids = {v.rule_id for v in result.violations}
        self.assertIn("CARC-PATIENT-RESPONSIBILITY-EXCEEDS-ALLOWED", rule_ids)
        self.assertIn("CARC-NSA-BALANCE-BILLING", rule_ids)

    def test_unknown_network_emergency_surfaces_review_finding(self) -> None:
        record = _claim(
            network_status=NetworkStatus.UNKNOWN,
            is_emergency_service=True,
            carc_adjustments=(CarcAdjustment("3", "10.00", group_code="PR"),),
        )
        result = AuditEngine(rules=[CarcConsistencyRule()]).audit(record)
        self.assertEqual(
            [v.rule_id for v in result.violations], ["CARC-NSA-NETWORK-UNKNOWN"]
        )

    # --- NCCI bundling ---------------------------------------------------
    def test_bundling_with_inactive_ncci_reference_warns(self) -> None:
        result = audit_carc_adjustments(
            [CarcAdjustment("97", "125.00")], ncci_edit_active=False
        )
        self.assertIn(
            "CARC-BUNDLING-WITHOUT-NCCI", {w.rule_id for w in result.warnings}
        )

    # --- strategic CARC --------------------------------------------------
    def test_group_prefixed_code_is_normalized(self) -> None:
        context = CarcContext(" co-16 ", rarc_code="n115")
        self.assertEqual(context.code, "16")
        self.assertEqual(context.group_code, "CO")
        result = assess_strategic_carc(context)
        self.assertEqual(
            [finding.rule_id for finding in result.findings],
            ["CARC-STRATEGIC-HIGH"],
        )

    def test_single_signal_does_not_flag(self) -> None:
        result = assess_strategic_carc(CarcContext("11", rarc_code="A001"))
        self.assertEqual(result.signals, ("strategic_code",))
        self.assertEqual(result.findings, ())

    def test_two_signals_escalate_to_medium(self) -> None:
        result = assess_strategic_carc(CarcContext("11", rarc_code="N115"))
        self.assertEqual(result.score, 2)
        self.assertEqual(result.findings[0].rule_id, "CARC-STRATEGIC-CODING")
        self.assertEqual(result.findings[0].severity, "MEDIUM")

    def test_overturn_rate_boundary_at_41_percent(self) -> None:
        def signals(rate: str) -> tuple[str, ...]:
            return assess_strategic_carc(
                CarcContext("11", rarc_code="N115", overturn_rate=Decimal(rate))
            ).signals

        self.assertNotIn("high_overturn_rate", signals("0.409"))
        self.assertNotIn("high_overturn_rate", signals("0.410"))
        self.assertIn("high_overturn_rate", signals("0.411"))

    def test_carc99_always_emits_undefined_meaning(self) -> None:
        for context in (
            CarcContext("99"),
            CarcContext("99", rarc_code="N115"),
            CarcContext("99", overturn_rate=Decimal("0.9")),
        ):
            rule_ids = {
                finding.rule_id for finding in assess_strategic_carc(context).findings
            }
            self.assertIn("CARC-NO-DEFINED-MEANING", rule_ids)
            self.assertNotIn("CARC-STRATEGIC-CODING", rule_ids)

    def test_co204_and_oa204_do_not_trigger_abn_missing(self) -> None:
        for group in ("CO", "OA"):
            result = assess_strategic_carc(
                CarcContext("204", group_code=group, abn_on_file=False)
            )
            self.assertNotIn(
                "CARC-ABN-MISSING", {finding.rule_id for finding in result.findings}
            )

    def test_missing_optional_fields_do_not_crash(self) -> None:
        result = assess_strategic_carc(
            CarcContext(
                "11",
                rarc_code=None,
                appeal_reason=None,
                overturn_rate=None,
                cpt_overturn_average=None,
            )
        )
        self.assertEqual(result.code, "11")

    def test_batch_order_matches_per_item_calls(self) -> None:
        contexts = [
            CarcContext("16", rarc_code="N115"),
            CarcContext("99"),
            CarcContext("11", rarc_code="N115"),
        ]
        batch = assess_strategic_carcs(contexts)
        expected = [
            finding
            for context in contexts
            for finding in assess_strategic_carc(context).findings
        ]
        self.assertEqual(list(batch.violations), expected)
        self.assertEqual(assess_strategic_carcs([]).violations, ())


class CompoundStrategicRuleTests(unittest.TestCase):
    def test_co16_with_generic_rarc_and_overturn_escalation(self) -> None:
        medium = evaluate_compound_strategic_rules([(" co-16 ", "")], ["n115"])
        self.assertEqual(len(medium), 1)
        self.assertEqual(medium[0]["rule_id"], "CARC-CO16-GENERIC-RARC")
        self.assertEqual(medium[0]["severity"], "MEDIUM")

        high = evaluate_compound_strategic_rules(
            [("CO-16", "")], ["N130"], overturn_rate=0.410
        )
        self.assertEqual(high[0]["severity"], "HIGH")

    def test_co16_with_specific_rarc_is_not_flagged(self) -> None:
        self.assertEqual(
            evaluate_compound_strategic_rules([("CO-16", "")], ["M127"]), []
        )

    def test_pr204_without_abn_deduplicated_and_suppressed_with_abn(self) -> None:
        no_abn = evaluate_compound_strategic_rules(
            [("PR-204", "x"), ("PR-204", "x")],
            ["N130"],
            abn_on_file=False,
        )
        self.assertEqual(len(no_abn), 1)
        self.assertEqual(no_abn[0]["rule_id"], "CARC-PR204-NO-ABN")
        self.assertEqual(no_abn[0]["severity"], "MEDIUM")

        with_abn = evaluate_compound_strategic_rules(
            [("PR-204", "x")], ["N130"], abn_on_file=True
        )
        self.assertEqual(with_abn, [])

    def test_oa99_volume_tiers(self) -> None:
        single = evaluate_compound_strategic_rules([("OA-99", "")], [])
        self.assertEqual(single, [])

        medium = evaluate_compound_strategic_rules(
            [("OA-99", ""), ("OA-99", "")], []
        )
        self.assertEqual(medium[0]["rule_id"], "CARC-OA99-VOLUME")
        self.assertEqual(medium[0]["severity"], "MEDIUM")

        high = evaluate_compound_strategic_rules([], [], oa99_batch_count=3)
        self.assertEqual(high[0]["severity"], "HIGH")

        high_rate = evaluate_compound_strategic_rules(
            [("OA-99", ""), ("OA-99", "")],
            [],
            overturn_rate=Decimal("0.5"),
        )
        self.assertEqual(high_rate[0]["severity"], "HIGH")

    def test_accepts_carc_adjustment_objects(self) -> None:
        result = evaluate_compound_strategic_rules(
            [CarcAdjustment("16", "1.00", group_code="CO")], ["N115"]
        )
        self.assertEqual(result[0]["rule_id"], "CARC-CO16-GENERIC-RARC")

    def test_invalid_rate_and_batch_count_rejected(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_compound_strategic_rules([], [], overturn_rate=Decimal("1.2"))
        with self.assertRaises(ValueError):
            evaluate_compound_strategic_rules([], [], oa99_batch_count=True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            evaluate_compound_strategic_rules([], [], oa99_batch_count=-1)


if __name__ == "__main__":
    unittest.main()
