import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "pack_diff_oracle.py"


class TestPackDiffOracle(unittest.TestCase):
    def test_no_diff(self):
        p = ROOT / "wildcards/fixtures/ncci_ptp_starter.json"
        r = subprocess.run([sys.executable, str(SCRIPT), str(p), str(p)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertTrue(obj["ok"])
        self.assertEqual(obj["delta_count"], 0)

    def test_diff_detected(self):
        base = json.loads((ROOT / "wildcards/fixtures/ncci_ptp_starter.json").read_text())
        mut = json.loads(json.dumps(base))
        mut["pairs"][0]["modifier_indicator"] = "9"
        with tempfile.TemporaryDirectory() as td:
            mp = Path(td) / "mut.json"
            mp.write_text(json.dumps(mut))
            r = subprocess.run([sys.executable, str(SCRIPT), str(ROOT / "wildcards/fixtures/ncci_ptp_starter.json"), str(mp), "--allow-diff"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            obj = json.loads(r.stdout)
            self.assertFalse(obj["ok"])
            self.assertGreater(obj["delta_count"], 0)


if __name__ == "__main__":
    unittest.main()
