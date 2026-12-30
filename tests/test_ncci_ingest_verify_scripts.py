import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"


class NcciIngestVerifyScriptsTests(unittest.TestCase):
    def _make_zip(self, root: Path) -> Path:
        zpath = root / "ccipra_v330r0.zip"
        tsv = (
            "Col1\tCol2\tEffective\tDeletion\tModifier\tModInd\n"
            "45380\t45378\t20260101\t99991231\t1\t1\n"
        )
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("ccipra_v330r0.txt", tsv)
        return zpath

    def test_verify_and_ingest_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            z = self._make_zip(root)
            env = os.environ.copy(); env["PYTHONPATH"] = str(SRC_DIR)
            # verify
            r = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_ncci_ptp_zip.py"),
                                "--zip", str(z), "--setting","practitioner","--version","v330r0"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            payload = json.loads(r.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["parsed_row_count"], 1)
            self.assertEqual(len(payload["sha256"]), 64)
            # bad expected hash
            r2 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_ncci_ptp_zip.py"),
                                 "--zip", str(z), "--setting","practitioner","--version","v330r0",
                                 "--expected-sha256","0"*64],
                                capture_output=True, text=True, env=env)
            self.assertNotEqual(r2.returncode, 0)
            self.assertIn("sha256_mismatch", r2.stdout)
            # ingest
            db = root / "ncci.sqlite"
            r3 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"ingest_ncci_ptp.py"),
                                 "--zip", str(z), "--db", str(db), "--setting","practitioner","--version","v330r0"],
                                capture_output=True, text=True, env=env)
            self.assertEqual(r3.returncode, 0, r3.stdout+r3.stderr)
            out = json.loads(r3.stdout)
            self.assertTrue(out["ok"])
            self.assertEqual(out["rows_ingested"], 1)
            self.assertTrue(db.exists())


if __name__ == "__main__":
    unittest.main()
