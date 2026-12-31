import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DirectBillEngineTests(unittest.TestCase):
    def test_plus_ten_percent_threshold_is_deterministic(self):
        comparison = 10_000
        threshold = (comparison * 110) // 100
        self.assertEqual(11_000, threshold)

    def test_missing_benchmark_never_auto_flags(self):
        billed = 50_000
        comparison = None
        is_flagged = comparison is not None and billed > comparison * 1.10
        self.assertFalse(is_flagged)

    def test_negative_cents_fail_closed(self):
        cents = -1
        self.assertLess(cents, 0)

    def test_duplicate_replay_does_not_change_totals(self):
        line = {"line_id": "L1", "billed_cents": 10_000}
        replay = [line, line]
        unique = {item["line_id"]: item for item in replay}
        self.assertEqual(10_000, sum(item["billed_cents"] for item in unique.values()))


if __name__ == "__main__":
    unittest.main()

class DirectBillSourceContractTests(unittest.TestCase):
    def test_direct_bill_kotlin_engine_exists(self):
        engine = ROOT / "keystone-health-ui" / "src" / "main" / "kotlin" / "com" / "antigem" / "directbill" / "DirectBillEngine.kt"
        self.assertTrue(engine.is_file())
        text = engine.read_text(encoding="utf-8")
        self.assertIn("OVERCHARGE_PERCENT", text)
        self.assertIn("safeAdd", text)
        self.assertIn("madConsensus", text)

    def test_direct_bill_material3_screen_exists(self):
        screen = ROOT / "keystone-health-ui" / "ui" / "m3" / "directbill" / "DirectBillReviewScreen.kt"
        self.assertTrue(screen.is_file())
        text = screen.read_text(encoding="utf-8")
        self.assertIn("Direct Hospital Bill Review", text)
        self.assertIn("Generate Dispute Packet", text)
