import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"


class GfeDriftCliTests(unittest.TestCase):
    def test_gfe_drift_cli_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            gfe = d / "gfe.csv"
            clm = d / "claim.csv"
            gfe.write_text("provider_npi,code,units,expected_amount\n1234567890,45378,1,1250.00\n1234567890,00812,1,420.00\n")
            clm.write_text("provider_npi,code,units,billed_amount\n1234567890,45378,1,1720.00\n1234567890,99214,1,240.00\n")
            out = d / "drift.json"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(SRC_DIR)
            r = subprocess.run([sys.executable, str(ROOT_DIR / "scripts" / "gfe_drift.py"),
                                "--gfe-csv", str(gfe), "--claim-csv", str(clm), "--out", str(out)],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            payload = json.loads(out.read_text())
            self.assertTrue(payload["ok"])
            by = {x["cpt_code"]: x for x in payload["lines"]}
            self.assertEqual(by["45378"]["status"], "OVER_GFE")
            self.assertEqual(by["45378"]["delta_cents"], 47000)
            self.assertEqual(by["00812"]["status"], "UNBILLED")
            self.assertEqual(by["99214"]["status"], "UNESTIMATED")


if __name__ == "__main__":
    unittest.main()
