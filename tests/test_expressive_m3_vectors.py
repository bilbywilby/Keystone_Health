import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ExpressiveM3VectorTests(unittest.TestCase):
    def test_exactly_ten_stable_add_on_ids(self):
        payload = json.loads((ROOT / "tests" / "fixtures" / "expressive_m3_vectors.json").read_text(encoding="utf-8"))
        ids = [item["id"] for item in payload["add_ons"]]
        self.assertEqual(10, len(ids))
        self.assertEqual(10, len(set(ids)))

    def test_every_add_on_has_ready_status_and_m3_surface(self):
        payload = json.loads((ROOT / "tests" / "fixtures" / "expressive_m3_vectors.json").read_text(encoding="utf-8"))
        for item in payload["add_ons"]:
            self.assertEqual("Ready", item["status"])
            self.assertTrue(item["m3"])


if __name__ == "__main__":
    unittest.main()
