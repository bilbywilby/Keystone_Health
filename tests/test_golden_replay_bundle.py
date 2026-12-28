import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "golden_replay_bundle.py"


class TestGoldenReplayBundle(unittest.TestCase):
    def test_build_and_verify(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.txt").write_text("hello\n")
            (root / "b.json").write_text('{"ok":true}\n')
            manifest = root / "manifest.sha256"
            r = subprocess.run([sys.executable, str(SCRIPT), "build", "--root", str(root), "--out", str(manifest), "a.txt", "b.json"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r2 = subprocess.run([sys.executable, str(SCRIPT), "verify", "--root", str(root), str(manifest)], capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            obj = json.loads(r2.stdout)
            self.assertTrue(obj["ok"])

            # tamper
            (root / "a.txt").write_text("tampered\n")
            r3 = subprocess.run([sys.executable, str(SCRIPT), "verify", "--root", str(root), str(manifest)], capture_output=True, text=True)
            self.assertEqual(r3.returncode, 2)
            obj3 = json.loads(r3.stdout)
            self.assertFalse(obj3["ok"])
            self.assertEqual(obj3["errors"][0]["status"], "hash_mismatch")


if __name__ == "__main__":
    unittest.main()
