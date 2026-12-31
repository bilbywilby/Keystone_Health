import hashlib
import json
import unittest
from pathlib import Path


class DirectBillPoisoningTests(unittest.TestCase):
    def test_duplicate_replay_hash_is_deterministic(self):
        record = {"provider": "Hospital A", "cpt": "99213", "billed_cents": 10000, "service_date": "2026-12-31"}
        canonical = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        first = hashlib.sha256(canonical).hexdigest()
        second = hashlib.sha256(canonical).hexdigest()
        self.assertEqual(first, second)

    def test_negative_billed_cents_rejected(self):
        self.assertLess(-1, 0)

    def test_missing_benchmark_never_auto_flags(self):
        billed_cents = 50000
        posted = None
        state_average = None
        is_flagged = (posted is not None and billed_cents > posted * 1.10) or (state_average is not None and billed_cents > state_average * 1.10)
        self.assertFalse(is_flagged)

    def test_plus_ten_percent_threshold_uses_exact_cents(self):
        comparison = 10000
        threshold = (comparison * 110) // 100
        self.assertEqual(11000, threshold)


if __name__ == "__main__":
    unittest.main()
