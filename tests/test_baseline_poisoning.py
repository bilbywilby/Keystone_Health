"""Tests for non-parametric baseline consensus guards."""

from __future__ import annotations

import unittest

from src.baseline_guards import (
    evaluate_consensus_anomaly,
    is_iqr_outlier,
    is_mad_outlier,
    is_percentile_outlier,
)


class TestOutlierFloodingResistance(unittest.TestCase):
    def test_mad_resists_extreme_flood_while_naive_mean_shifts(self) -> None:
        clean_charges = [120.0, 125.0, 118.0, 130.0, 122.0, 127.0, 119.0, 124.0]
        flooded_baseline = clean_charges + [50_000.0, 75_000.0, 100_000.0]
        target_overcharge = 650.0

        naive_mean = sum(flooded_baseline) / len(flooded_baseline)
        self.assertGreater(naive_mean, 20_000.0)
        self.assertTrue(is_mad_outlier(target_overcharge, flooded_baseline))

    def test_iqr_and_percentile_flag_moderate_overcharge_against_clean_cohort(
        self,
    ) -> None:
        clean_charges = [100.0, 105.0, 110.0, 115.0, 120.0, 125.0, 130.0, 135.0]
        suspicious_charge = 420.0

        self.assertTrue(is_iqr_outlier(suspicious_charge, clean_charges))
        self.assertTrue(is_percentile_outlier(suspicious_charge, clean_charges))

        consensus = evaluate_consensus_anomaly(
            suspicious_charge, clean_charges, min_votes=2
        )
        self.assertGreaterEqual(consensus["vote_count"], 2)
        self.assertTrue(consensus["is_anomaly"])

    def test_normal_claim_does_not_trigger_consensus_anomaly(self) -> None:
        clean_charges = [200.0, 210.0, 205.0, 215.0, 195.0, 220.0, 208.0, 212.0]
        consensus = evaluate_consensus_anomaly(214.0, clean_charges, min_votes=2)
        self.assertFalse(consensus["is_anomaly"])
        self.assertLess(consensus["vote_count"], 2)


class TestConsensusGatingAndBaselineIsolation(unittest.TestCase):
    def test_single_vote_rejected_when_two_votes_required(self) -> None:
        # Tight baseline of identical values: MAD == 0 and IQR == 0, so only the
        # percentile detector fires for 160.0 (100 -> 160 is 1.6x).
        uniform_baseline = [100.0] * 10
        candidate = 160.0

        self.assertFalse(is_mad_outlier(candidate, uniform_baseline))
        self.assertFalse(is_iqr_outlier(candidate, uniform_baseline))
        self.assertTrue(is_percentile_outlier(candidate, uniform_baseline))

        consensus = evaluate_consensus_anomaly(
            candidate, uniform_baseline, min_votes=2
        )
        self.assertEqual(consensus["vote_count"], 1)
        self.assertFalse(consensus["is_anomaly"])

    def test_frozen_reference_baseline_prevents_poisoning(self) -> None:
        frozen_baseline = [150.0, 155.0, 148.0, 160.0, 152.0, 158.0, 149.0, 154.0]
        poisoned_batch = [250_000.0, 300_000.0, 400_000.0, 500_000.0]
        legitimate_high_claim = 850.0

        frozen = evaluate_consensus_anomaly(
            legitimate_high_claim, frozen_baseline, min_votes=2
        )
        self.assertTrue(frozen["is_anomaly"])

        polluted = evaluate_consensus_anomaly(
            legitimate_high_claim, frozen_baseline + poisoned_batch, min_votes=2
        )
        self.assertFalse(polluted["is_anomaly"])

    def test_empty_baseline_returns_no_false_anomaly(self) -> None:
        for empty in ([], ()):
            with self.subTest(empty=empty):
                result = evaluate_consensus_anomaly(500.0, list(empty), min_votes=2)
                self.assertEqual(result["vote_count"], 0)
                self.assertFalse(result["is_anomaly"])


if __name__ == "__main__":
    unittest.main()
