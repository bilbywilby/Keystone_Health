import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "cob_reconcile_check.py"
GOLDEN = ROOT / "tests" / "fixtures" / "cob_golden" / "expected_check.json"
MANIFEST = ROOT / "tests" / "fixtures" / "cob_golden" / "manifest.sha256"
BUNDLE = ROOT / "scripts" / "golden_replay_bundle.py"


class TestCobGoldenReplay(unittest.TestCase):
    def test_manifest_pinned(self):
        r = subprocess.run([sys.executable, str(BUNDLE), "verify", "--root", str(GOLDEN.parent), str(MANIFEST)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_output_matches_golden(self):
        r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        actual = json.loads(r.stdout)
        expected = json.loads(GOLDEN.read_text())
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
