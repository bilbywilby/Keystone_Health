import unittest

from src.appeal_router import (
    AppealFacts,
    TRACK_NAMES,
    resolve_self_funded_federal_external_review,
    route_tracks,
)


class TestAppealRouterHarness(unittest.TestCase):
    """Harness covering AppealFacts normalization, six tracks and federal resolution."""

    def test_all_expected_tracks_present_on_every_route(self):
        tracks = route_tracks({"issuingStateCode": "PA"})
        self.assertEqual(tuple(tracks.keys()), TRACK_NAMES)

    def test_mixed_clinical_and_benefit_denial_is_indeterminate(self):
        tracks = route_tracks(
            {
                "market": "COMMERCIAL_PID",
                "fundingType": "FULLY_INSURED",
                "issuingStateCode": "PA",
                "internalAppealExhausted": True,
                "denialBasis": "MIXED_CLINICAL_AND_BENEFIT",
            }
        )
        self.assertEqual(tracks["PLAN_INTERNAL_APPEAL"], "Applicable")
        self.assertEqual(tracks["STATE_EXTERNAL_REVIEW"], "Indeterminate")
        self.assertEqual(tracks["MEDICAID_EXTERNAL_GRIEVANCE"], "Excluded")

    def test_benefit_and_eligibility_denials_are_excluded_from_state_review(self):
        for basis in ("BENEFIT", "ELIGIBILITY"):
            with self.subTest(denialBasis=basis):
                tracks = route_tracks(
                    {
                        "market": "COMMERCIAL_PID",
                        "fundingType": "FULLY_INSURED",
                        "issuingStateCode": "PA",
                        "internalAppealExhausted": True,
                        "denialBasis": basis,
                    }
                )
                self.assertEqual(tracks["STATE_EXTERNAL_REVIEW"], "Excluded")

    def test_internal_appeal_exhausted_gating_on_state_review(self):
        for exhausted, expected in ((True, "Applicable"), (False, "Excluded"), (None, "Indeterminate")):
            with self.subTest(internalAppealExhausted=exhausted):
                tracks = route_tracks(
                    {
                        "market": "COMMERCIAL_PID",
                        "fundingType": "FULLY_INSURED",
                        "issuingStateCode": "PA",
                        "internalAppealExhausted": exhausted,
                        "denialBasis": "CLINICAL",
                    }
                )
                self.assertEqual(tracks["STATE_EXTERNAL_REVIEW"], expected)

    def test_medicaid_managed_care_dual_track_and_unknown_managed_care(self):
        mc_tracks = route_tracks(
            {
                "market": "MEDICAID",
                "managedCare": True,
                "issuingStateCode": "PA",
            }
        )
        self.assertEqual(mc_tracks["MEDICAID_EXTERNAL_GRIEVANCE"], "Applicable")
        self.assertEqual(mc_tracks["STATE_FAIR_HEARING"], "Applicable")
        self.assertEqual(mc_tracks["STATE_EXTERNAL_REVIEW"], "Excluded")
        self.assertEqual(mc_tracks["FEDERAL_EXTERNAL_REVIEW"], "Excluded")

        for unknown_mc in (None, "", "UNKNOWN"):
            with self.subTest(managedCare=unknown_mc):
                unk_tracks = route_tracks(
                    {
                        "market": "MEDICAID",
                        "managedCare": unknown_mc,
                        "issuingStateCode": "PA",
                    }
                )
                self.assertEqual(unk_tracks["MEDICAID_EXTERNAL_GRIEVANCE"], "Indeterminate")
                self.assertEqual(unk_tracks["STATE_FAIR_HEARING"], "Indeterminate")

    def test_chip_fair_hearing_remains_indeterminate(self):
        tracks = route_tracks(
            {
                "market": "CHIP",
                "managedCare": True,
                "issuingStateCode": "PA",
            }
        )
        self.assertEqual(tracks["MEDICAID_EXTERNAL_GRIEVANCE"], "Applicable")
        self.assertEqual(tracks["STATE_FAIR_HEARING"], "Indeterminate")
        self.assertEqual(tracks["STATE_EXTERNAL_REVIEW"], "Excluded")

    def test_non_pa_issuing_state_excludes_pa_tracks_regardless_of_residence(self):
        tracks = route_tracks(
            {
                "market": "COMMERCIAL_PID",
                "fundingType": "FULLY_INSURED",
                "residenceStateCode": "PA",
                "issuingStateCode": "NY",
                "internalAppealExhausted": True,
                "denialBasis": "CLINICAL",
            }
        )
        self.assertEqual(tracks["STATE_EXTERNAL_REVIEW"], "Excluded")
        self.assertEqual(tracks["MEDICAID_EXTERNAL_GRIEVANCE"], "Excluded")
        self.assertEqual(tracks["STATE_FAIR_HEARING"], "Excluded")

    def test_self_funded_federal_review_resolution_matrix(self):
        base = {
            "market": "COMMERCIAL_SELF_FUNDED",
            "fundingType": "SELF_FUNDED",
            "issuingStateCode": "PA",
            "grandfatheredStatus": "NON_GRANDFATHERED",
            "denialBasis": "CLINICAL",
            "internalAppealExhausted": True,
        }
        self.assertEqual(route_tracks(base)["FEDERAL_EXTERNAL_REVIEW"], "Applicable")
        self.assertEqual(route_tracks(base)["STATE_EXTERNAL_REVIEW"], "Excluded")

        for missing_key in ("grandfatheredStatus", "denialBasis", "internalAppealExhausted"):
            with self.subTest(missing=missing_key):
                partial = dict(base)
                partial[missing_key] = None
                self.assertEqual(route_tracks(partial)["FEDERAL_EXTERNAL_REVIEW"], "Indeterminate")

        self.assertEqual(
            route_tracks({**base, "internalAppealExhausted": False})["FEDERAL_EXTERNAL_REVIEW"],
            "Excluded",
        )
        self.assertEqual(
            route_tracks({**base, "denialBasis": "ELIGIBILITY"})["FEDERAL_EXTERNAL_REVIEW"],
            "Excluded",
        )

        self.assertEqual(
            route_tracks(
                {**base, "grandfatheredStatus": "GRANDFATHERED", "voluntaryExternalReviewOffered": False}
            )["FEDERAL_EXTERNAL_REVIEW"],
            "Excluded",
        )
        self.assertEqual(
            route_tracks(
                {**base, "grandfatheredStatus": "GRANDFATHERED", "voluntaryExternalReviewOffered": None}
            )["FEDERAL_EXTERNAL_REVIEW"],
            "Indeterminate",
        )
        self.assertEqual(
            route_tracks(
                {**base, "grandfatheredStatus": "GRANDFATHERED", "voluntaryExternalReviewOffered": True}
            )["FEDERAL_EXTERNAL_REVIEW"],
            "Applicable",
        )

    def test_appeal_facts_dataclass_normalization(self):
        facts = AppealFacts.from_mapping(
            {
                "fundingType": "self_funded",
                "issuingStateCode": "pa",
                "grandfatheredStatus": "non_grandfathered",
                "denialBasis": "nsa_cost_sharing",
                "internalAppealExhausted": "deemed_exhausted",
            }
        )
        self.assertEqual(facts.issuingStateCode, "PA")
        self.assertEqual(route_tracks(facts)["FEDERAL_EXTERNAL_REVIEW"], "Applicable")


if __name__ == "__main__":
    unittest.main()
