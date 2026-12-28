import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class EobDiffTests(unittest.TestCase):
    def test_detects_added_removed_changed(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            old = td / "old.json"
            new = td / "new.json"
            old.write_text(json.dumps([
                {"claim_id": "C1", "allowed_amount": 100.00, "status": "paid"},
                {"claim_id": "C2", "allowed_amount": 50.00, "status": "paid"},
            ]), encoding="utf-8")
            new.write_text(json.dumps([
                {"claim_id": "C1", "allowed_amount": 120.00, "status": "paid"},
                {"claim_id": "C3", "allowed_amount": 30.00, "status": "denied"},
            ]), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT/"scripts/eob_diff.py"), str(old), str(new)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            obj = json.loads(r.stdout)
            self.assertEqual(obj["added_keys"], ["C3"])
            self.assertEqual(obj["removed_keys"], ["C2"])
            self.assertEqual(obj["changed_count"], 1)
            self.assertEqual(obj["total_amount_delta"], 20.0)

    def test_fail_on_change(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            a = td / "a.json"; b = td / "b.json"
            a.write_text('[{"claim_id":"C1","allowed_amount":1}]', encoding="utf-8")
            b.write_text('[{"claim_id":"C1","allowed_amount":2}]', encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT/"scripts/eob_diff.py"), str(a), str(b), "--fail-on-change"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)

if __name__ == "__main__":
    unittest.main()
