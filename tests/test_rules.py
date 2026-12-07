"""Unit tests for all modular audit rule handlers and the RuleRegistry."""

from __future__ import annotations

import sys
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.config_loader import load_audit_config
from med_audit.models import AuditFinding, RawClaimInput, SanitizedClaim
from med_audit.registry import RuleRegistry, default_registry
from med_audit import rules as _loaded_rules  # noqa: F401
from med_audit.sanitizer import PiiSanitizer


class TestRegulatoryRules(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_audit_config()
        self.sanitizer = PiiSanitizer(salt="rule-test-salt")

    def _eval(self, raw: RawClaimInput) -> list[AuditFinding]:
        sanitized = self.sanitizer.sanitize(raw).sanitized_claim
        findings, _ = default_registry.evaluate_all(sanitized, self.config)
        return findings

    def test_fdcpa_validation_and_cease_collection(self) -> None:
        raw = RawClaimInput(
            case_id="FDCPA-1",
            audit_date=date(2026, 12, 7),
            debt_holder_type="third_party_collector",
            initial_collection_contact_date=date(2026, 11, 1),
            validation_notice_sent_date=None,
            written_dispute_sent_date=date(2026, 11, 10),
            continued_collection_during_dispute=True,
            false_or_misleading_representation=True,
            demanded_amount=Decimal("500.00"),
        )
        ids = {f.rule_id for f in self._eval(raw)}
        self.assertIn("fdcpa_validation_notice_missing", ids)
        self.assertIn("fdcpa_cease_collection_violation", ids)
        self.assertIn("fdcpa_false_representations", ids)

    def test_pa_fceua_first_party_and_threats(self) -> None:
        raw = RawClaimInput(
            case_id="FCEUA-1",
            audit_date=date(2026, 12, 7),
            state="PA",
            debt_holder_type="first_party_provider",
            threatened_arrest_or_unlawful_action=True,
            false_or_misleading_representation=True,
            demanded_amount=Decimal("400.00"),
        )
        ids = {f.rule_id for f in self._eval(raw)}
        self.assertIn("fceua_unlawful_threats", ids)
        self.assertIn("fceua_first_party_misrepresentation", ids)

    def test_pa_sol_4_year_and_leap_day_safety(self) -> None:
        raw = RawClaimInput(
            case_id="SOL-1",
            audit_date=date(2026, 12, 7),
            state="PA",
            debt_holder_type="third_party_collector",
            last_payment_or_default_date=date(2020, 2, 29),
            threatened_lawsuit_on_time_barred=True,
            demanded_amount=Decimal("900.00"),
        )
        ids = {f.rule_id for f in self._eval(raw)}
        self.assertIn("pa_sol_time_barred_debt", ids)
        self.assertIn("reg_f_time_barred_lawsuit_threat", ids)

    def test_irs_501r_moratorium_fap_and_agb(self) -> None:
        raw = RawClaimInput(
            case_id="501R-1",
            audit_date=date(2026, 12, 7),
            hospital_tax_exempt_501c3=True,
            debt_holder_type="first_party_provider",
            first_discharge_bill_date=date(2026, 10, 1),
            fap_application_date=date(2026, 11, 1),
            eca_initiated=True,
            eca_initiated_date=date(2026, 11, 15),
            eca_prior_notice_date=None,
            fap_policy_disclosed=False,
            agb_cap_amount=Decimal("1200.00"),
            demanded_amount=Decimal("2000.00"),
        )
        findings = self._eval(raw)
        ids = {f.rule_id for f in findings}
        self.assertIn("irs_501r_eca_moratorium_violation", ids)
        self.assertIn("irs_501r_missing_30day_eca_notice", ids)
        self.assertIn("irs_501r_eca_during_fap_review", ids)
        self.assertIn("irs_501r_fap_not_disclosed", ids)
        self.assertIn("irs_501r_agb_cap_exceeded", ids)

        agb_finding = next(f for f in findings if f.rule_id == "irs_501r_agb_cap_exceeded")
        self.assertEqual(agb_finding.potential_overcharge, Decimal("800.00"))

    def test_nsa_balance_billing_consent_idr_and_batching(self) -> None:
        raw = RawClaimInput(
            case_id="NSA-1",
            audit_date=date(2026, 12, 7),
            debt_holder_type="first_party_provider",
            provider_network_status="out_of_network",
            facility_network_status="in_network",
            service_category="post_stabilization",
            notice_and_consent_signed=True,
            notice_and_consent_voluntary=False,
            notice_and_consent_hours_prior=1,
            notice_language_top_15_available=False,
            qpa_disclosed=False,
            open_negotiation_start_date=date(2026, 11, 16),
            idr_batch_line_item_count=55,
            in_network_cost_share=Decimal("300.00"),
            demanded_amount=Decimal("2500.00"),
        )
        findings = self._eval(raw)
        ids = {f.rule_id for f in findings}
        self.assertIn("nsa_invalid_notice_and_consent", ids)
        self.assertIn("nsa_prohibited_balance_billing", ids)
        self.assertIn("nsa_qpa_disclosure_missing", ids)
        self.assertIn("nsa_idr_open_negotiation_active", ids)
        self.assertIn("nsa_idr_batch_limit_exceeded", ids)

        bb = next(f for f in findings if f.rule_id == "nsa_prohibited_balance_billing")
        self.assertEqual(bb.potential_overcharge, Decimal("2200.00"))

    def test_decimal_variance_in_network_writeoff_and_duplicates(self) -> None:
        raw = RawClaimInput(
            case_id="VAR-1",
            audit_date=date(2026, 12, 7),
            debt_holder_type="first_party_provider",
            provider_network_status="in_network",
            billed_amount=Decimal("1000.00"),
            allowed_or_qpa_amount=Decimal("600.00"),
            insurance_paid_amount=Decimal("450.00"),
            payments_credited=Decimal("50.00"),
            duplicate_or_unbundled_charges=Decimal("125.00"),
            demanded_amount=Decimal("550.00"),
        )
        findings = self._eval(raw)
        ids = {f.rule_id for f in findings}
        self.assertIn("variance_duplicate_or_unbundled", ids)
        self.assertIn("variance_ledger_mismatch", ids)
        self.assertIn("variance_in_network_writeoff_omitted", ids)

    def test_mpfs_pricing_heuristic_outlier(self) -> None:
        raw = RawClaimInput(
            case_id="MPFS-1",
            audit_date=date(2026, 12, 7),
            debt_holder_type="first_party_provider",
            billed_amount=Decimal("1500.00"),
            mpfs_benchmark_amount=Decimal("300.00"),
            demanded_amount=Decimal("1500.00"),
        )
        findings = self._eval(raw)
        ids = {f.rule_id for f in findings}
        self.assertIn("variance_mpfs_markup_outlier", ids)
        mpfs_finding = next(f for f in findings if f.rule_id == "variance_mpfs_markup_outlier")
        self.assertEqual(mpfs_finding.potential_overcharge, Decimal("1200.00"))

    def test_pa_iro_act68_and_wage_garnishment_ban(self) -> None:
        raw = RawClaimInput(
            case_id="PA-IRO-1",
            audit_date=date(2026, 12, 7),
            state="PA",
            debt_holder_type="first_party_provider",
            carc_code="CO-50",
            rarc_code="N130",
            internal_appeal_denied_date=date(2026, 10, 15),
            medical_necessity_criteria_cited=False,
            erisa_plan_status="unknown",
            wage_garnishment_threatened=True,
            demanded_amount=Decimal("1800.00"),
        )
        findings = self._eval(raw)
        ids = {f.rule_id for f in findings}
        self.assertIn("pa_wage_garnishment_ban_violation", ids)
        self.assertIn("pa_act68_co50_n130_violation", ids)
        self.assertIn("pa_iro_external_review_window", ids)
        self.assertIn("pa_iro_ask_employer_erisa", ids)

        iro = next(f for f in findings if f.rule_id == "pa_iro_external_review_window")
        self.assertEqual(iro.evidence["iro_deadline"], "2027-02-15")

    def test_custom_registry_decoupling(self) -> None:
        custom = RuleRegistry()

        @custom.register("custom_check", "Custom", "Test custom handler", order=1)
        def _handler(claim: SanitizedClaim, cfg: dict) -> list[AuditFinding]:
            return [
                AuditFinding(
                    rule_id="custom_hit",
                    category="Custom",
                    title="Custom Hit",
                    citation="Custom § 1",
                    severity="low",
                    description="Triggered",
                    recommended_action="None",
                )
            ]

        sanitized = self.sanitizer.sanitize(
            RawClaimInput(case_id="CUST-1", audit_date=date(2026, 12, 7))
        ).sanitized_claim
        findings, evaluated = custom.evaluate_all(sanitized, self.config)
        self.assertEqual(evaluated, ["custom_check"])
        self.assertEqual(len(findings), 1)


if __name__ == "__main__":
    unittest.main()
