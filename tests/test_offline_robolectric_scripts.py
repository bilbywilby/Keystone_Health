import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OfflineRobolectricScriptTests(unittest.TestCase):
    def test_extractor_is_present_and_fail_closed(self):
        script = (ROOT / "scripts" / "extract_offline_robolectric.sh").read_text(encoding="utf-8")
        self.assertIn("No Robolectric artifacts found", script)
        self.assertIn("MANIFEST.sha256", script)
        self.assertIn("os.path.islink", script)

    def test_seeder_enforces_allow_network_zero(self):
        script = (ROOT / "scripts" / "seed_offline_robolectric.sh").read_text(encoding="utf-8")
        self.assertIn('ALLOW_NETWORK="${ALLOW_NETWORK:-0}"', script)
        self.assertIn("ALLOW_NETWORK must be 0", script)
        self.assertIn("--offline", script)


if __name__ == "__main__":
    unittest.main()
