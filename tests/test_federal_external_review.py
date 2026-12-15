import unittest

from src.federal_external_review import (
    apply_self_funded_federal_review,
    resolve_self_funded_federal_external_review,
)


class TestFederalExternalReviewResolution(unittest.TestCase):
    """Unit tests for resolving FEDERAL_EXTERNAL_REVIEW on self-funded plans."""

    def _base_self_funded_facts(self, **overrides):
        facts = {
            "fundingType": "SELF_FUNDED",
            "issuingStateCode": "PA",
            "grandfatheredStatus": "NON_GRANDFATHERED",
            "denialBasis": "CLINICAL",
            "internalAppealExhausted": True,
        }
        facts.update(overrides)
        return facts

    def test_non_grandfathered_clinical_denial_with_exhausted_appeal_is_applicable(self):
        facts = self._base_self_funded_facts()
        self.assertEqual(resolve_self_funded_federal_external_review(facts), "Applicable")

    def test_deemed_exhausted_and_nsa_cost_sharing_basis_are_applicable(self):
        for basis in ("CLINICAL", "MEDICAL_NECESSITY", "RESCISSION", "NSA_COST_SHARING"):
            for exhaustion in (True, "DEEMED_EXHAUSTED", "WAIVED"):
                with self.subTest(denialBasis=basis, internalAppealExhausted=exhaustion):
                    facts = self._base_self_funded_facts(
                        denialBasis=basis,
                        internalAppealExhausted=exhaustion,
                    )
                    self.assertEqual(
                        resolve_self_funded_federal_external_review(facts),
                        "Applicable",
                    )

    def test_unexhausted_internal_appeal_without_exception_is_excluded(self):
        facts = self._base_self_funded_facts(internalAppealExhausted=False)
        self.assertEqual(resolve_self_funded_federal_external_review(facts), "Excluded")

    def test_deemed_exhausted_flag_overrides_false_internal_appeal_status(self):
        facts = self._base_self_funded_facts(
            internalAppealExhausted=False,
            deemedExhausted=True,
        )
        self.assertEqual(resolve_self_funded_federal_external_review(facts), "Applicable")

    def test_pure_plan_eligibility_denial_is_excluded(self):
        for basis in ("ELIGIBILITY", "PLAN_ELIGIBILITY", "ADMINISTRATIVE_ELIGIBILITY"):
            with self.subTest(denialBasis=basis):
                facts = self._base_self_funded_facts(denialBasis=basis)
                self.assertEqual(
                    resolve_self_funded_federal_external_review(facts),
                    "Excluded",
                )

    def test_mixed_or_unknown_denial_basis_stays_indeterminate(self):
        for basis in (None, "", "UNKNOWN", "MIXED", "MIXED_CLINICAL_AND_BENEFIT", "BENEFIT_CAP"):
            with self.subTest(denialBasis=basis):
                facts = self._base_self_funded_facts(denialBasis=basis)
                self.assertEqual(
                    resolve_self_funded_federal_external_review(facts),
                    "Indeterminate",
                )

    def test_unknown_or_missing_grandfathered_status_stays_indeterminate(self):
        for status in (None, "", "UNKNOWN"):
            with self.subTest(grandfatheredStatus=status):
                facts = self._base_self_funded_facts(grandfatheredStatus=status)
                self.assertEqual(
                    resolve_self_funded_federal_external_review(facts),
                    "Indeterminate",
                )

    def test_unknown_or_missing_exhaustion_stays_indeterminate(self):
        for exhaustion in (None, "", "UNKNOWN"):
            with self.subTest(internalAppealExhausted=exhaustion):
                facts = self._base_self_funded_facts(internalAppealExhausted=exhaustion)
                self.assertEqual(
                    resolve_self_funded_federal_external_review(facts),
                    "Indeterminate",
                )

    def test_grandfathered_plan_voluntary_review_matrix(self):
        excluded_facts = self._base_self_funded_facts(
            grandfatheredStatus="GRANDFATHERED",
            voluntaryExternalReviewOffered=False,
        )
        self.assertEqual(
            resolve_self_funded_federal_external_review(excluded_facts),
            "Excluded",
        )

        indeterminate_facts = self._base_self_funded_facts(
            grandfatheredStatus="GRANDFATHERED",
            voluntaryExternalReviewOffered=None,
        )
        self.assertEqual(
            resolve_self_funded_federal_external_review(indeterminate_facts),
            "Indeterminate",
        )

        applicable_facts = self._base_self_funded_facts(
            grandfatheredStatus="GRANDFATHERED",
            voluntaryExternalReviewOffered=True,
        )
        self.assertEqual(
            resolve_self_funded_federal_external_review(applicable_facts),
            "Applicable",
        )

    def test_non_self_funded_plan_is_excluded_by_self_funded_resolver(self):
        facts = self._base_self_funded_facts(fundingType="FULLY_INSURED")
        self.assertEqual(resolve_self_funded_federal_external_review(facts), "Excluded")

    def test_funding_type_matrix(self):
        self.assertEqual(
            resolve_self_funded_federal_external_review(
                self._base_self_funded_facts(fundingType="FULLY_INSURED")
            ),
            "Excluded",
        )
        for value in (None, "", "UNKNOWN", "LEVEL_FUNDED"):
            with self.subTest(value=value):
                self.assertEqual(
                    resolve_self_funded_federal_external_review(
                        self._base_self_funded_facts(fundingType=value)
                    ),
                    "Indeterminate",
                )

    def test_missing_funding_type_key_is_indeterminate(self):
        facts = self._base_self_funded_facts()
        del facts["fundingType"]
        self.assertEqual(resolve_self_funded_federal_external_review(facts), "Indeterminate")

    def test_grandfathered_with_voluntary_review_still_checks_denial_basis(self):
        facts = self._base_self_funded_facts(
            grandfatheredStatus="GRANDFATHERED",
            voluntaryExternalReviewOffered=True,
            denialBasis="BENEFIT_CAP",
        )
        self.assertEqual(resolve_self_funded_federal_external_review(facts), "Indeterminate")

    def test_override_flag_false_or_unknown_does_not_apply(self):
        for flag_value in (False, None, "UNKNOWN"):
            with self.subTest(flag_value=flag_value):
                facts = self._base_self_funded_facts(
                    internalAppealExhausted=False,
                    deemedExhausted=flag_value,
                )
                self.assertEqual(resolve_self_funded_federal_external_review(facts), "Excluded")

    def test_nested_appeal_deemed_exhausted_overrides_top_level(self):
        facts = self._base_self_funded_facts(
            internalAppealExhausted=False,
            deemedExhausted=False,
            appeal={"deemedExhausted": True},
        )
        self.assertEqual(resolve_self_funded_federal_external_review(facts), "Applicable")

    def test_nested_appeal_waived_and_expedited(self):
        facts = self._base_self_funded_facts(
            internalAppealExhausted=False,
            appeal={"internal": {"waived": True}, "expeditedRequested": True},
        )
        self.assertEqual(resolve_self_funded_federal_external_review(facts), "Applicable")

    def test_whitespace_padded_tokens_normalize(self):
        self.assertEqual(
            resolve_self_funded_federal_external_review(
                self._base_self_funded_facts(internalAppealExhausted="  WAIVED  ")
            ),
            "Applicable",
        )
        self.assertEqual(
            resolve_self_funded_federal_external_review(
                self._base_self_funded_facts(internalAppealExhausted="  \t\n ")
            ),
            "Indeterminate",
        )

    def test_numeric_flags_are_not_coerced(self):
        for value in (0, 1):
            with self.subTest(value=value):
                self.assertEqual(
                    resolve_self_funded_federal_external_review(
                        self._base_self_funded_facts(internalAppealExhausted=value)
                    ),
                    "Indeterminate",
                )

    def test_apply_helper_preserves_existing_tracks(self):
        existing = {
            "PLAN_INTERNAL_APPEAL": "Applicable",
            "STATE_EXTERNAL_REVIEW": "Excluded",
        }
        facts = self._base_self_funded_facts()
        updated = apply_self_funded_federal_review(facts, existing)

        self.assertEqual(updated["PLAN_INTERNAL_APPEAL"], "Applicable")
        self.assertEqual(updated["STATE_EXTERNAL_REVIEW"], "Excluded")
        self.assertEqual(updated["FEDERAL_EXTERNAL_REVIEW"], "Applicable")


if __name__ == "__main__":
    unittest.main()
