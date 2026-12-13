"""Unit tests for the publication firewall."""

from __future__ import annotations

import unittest

from src.disclosure_control import (
    DEFAULT_MIN_COHORT_SIZE,
    evaluate_aggregate_release,
    format_rows_for_publication,
)


class TestDisclosureControl(unittest.TestCase):
    def test_default_threshold_is_eleven(self) -> None:
        self.assertEqual(DEFAULT_MIN_COHORT_SIZE, 11)

    def test_suppresses_below_threshold_and_keeps_at_or_above(self) -> None:
        rows = [
            {"status": "disputed", "count": 10},
            {"status": "resolved", "count": 11},
            {"status": "pending", "count": 25},
        ]
        decision = evaluate_aggregate_release(rows, secondary_suppression=False)
        self.assertEqual(decision.suppressed_count, 1)
        self.assertEqual(decision.released_count, 2)
        self.assertIsNone(decision.released_rows[0].published_count)
        self.assertTrue(decision.released_rows[0].suppressed)
        self.assertEqual(decision.released_rows[1].published_count, 11)
        self.assertFalse(decision.released_rows[1].suppressed)

    def test_secondary_suppression_prevents_group_differencing(self) -> None:
        rows = [
            {"region": "RA1", "status": "a", "count": 4},
            {"region": "RA1", "status": "b", "count": 12},
            {"region": "RA1", "status": "c", "count": 30},
        ]
        decision = evaluate_aggregate_release(
            rows,
            group_by_key="region",
            secondary_suppression=True,
        )
        self.assertEqual(decision.suppressed_count, 2)
        self.assertEqual(decision.released_count, 1)
        self.assertTrue(decision.released_rows[0].suppressed)
        self.assertTrue(decision.released_rows[1].suppressed)
        self.assertEqual(decision.released_rows[2].published_count, 30)

    def test_blocks_publication_when_named_entity_needs_review(self) -> None:
        rows = [{"carrier": "Carrier Alpha", "status": "open", "count": 40}]
        decision = evaluate_aggregate_release(rows)
        self.assertTrue(decision.human_review_required)
        with self.assertRaises(PermissionError):
            format_rows_for_publication(
                decision, block_unreviewed_named_entities=True
            )

    def test_publishes_unreviewed_anonymous_aggregates(self) -> None:
        rows = [
            {"status": "open", "count": 40},
            {"status": "small", "count": 3},
        ]
        decision = evaluate_aggregate_release(rows)
        formatted = format_rows_for_publication(decision)
        self.assertEqual(formatted[0]["count"], 40)
        self.assertEqual(formatted[1]["count"], "<SUPPRESSED>")

    def test_rejects_invalid_counts(self) -> None:
        for bad in (True, -1, "10", 10.5):
            with self.subTest(bad):
                with self.assertRaises((TypeError, ValueError)):
                    evaluate_aggregate_release([{"status": "x", "count": bad}])
        with self.assertRaises(KeyError):
            evaluate_aggregate_release([{"status": "x"}])


if __name__ == "__main__":
    unittest.main()
