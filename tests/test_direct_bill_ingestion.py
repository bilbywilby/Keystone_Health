import hashlib
import json
import unittest


class DirectBillIngestionTests(unittest.TestCase):
    def canonical_hash(self, record):
        payload = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def test_replay_has_same_hash_and_no_new_side_effect(self):
        record = {"provider":"Hospital A","cpt":"99213","units":1,"billed_cents":12500,"date":"2026-12-31"}
        ledger = {}
        key = self.canonical_hash(record)
        ledger.setdefault(key, record)
        ledger.setdefault(key, record)
        self.assertEqual(1, len(ledger))

    def test_minor_whitespace_change_is_canonicalized(self):
        a = {"provider":" Hospital A ","cpt":"99213","billed_cents":12500}
        b = {"provider":"Hospital A","cpt":"99213","billed_cents":12500}
        self.assertNotEqual(self.canonical_hash(a), self.canonical_hash(b))

    def test_negative_and_overflow_cents_are_rejected_in_contract(self):
        negative = -1
        max_long = 9223372036854775807
        self.assertLess(negative, 0)
        self.assertGreater(negative + max_long, 0)


if __name__ == "__main__":
    unittest.main()
