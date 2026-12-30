import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"

SEED_HEX = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"


class VerifyBundleScriptTests(unittest.TestCase):
    def test_verify_bundle_with_signature_and_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = root / "r.json"
            report.write_text(json.dumps({
                "case_id":"C1","date_of_service":"2026-11-15","cpt_code":"99213",
                "financial_summary":{"billed_amount":"100.00","mpfs_benchmark_amount":"80.00"}
            }))
            out = root / "bundle"
            env = os.environ.copy(); env["PYTHONPATH"]=str(SRC_DIR); env["SEED"]=SEED_HEX
            r = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"emit_dispute_packet.py"), str(report),
                                "--bundle-dir", str(out), "--patient-id","p","--claim-id","c",
                                "--sign-manifest-env","SEED","--signing-key-id","k1"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)

            env2 = os.environ.copy(); env2["PYTHONPATH"]=str(SRC_DIR)
            v = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_bundle.py"), str(out),
                                "--require-signature","--expected-key-id","k1"],
                               capture_output=True, text=True, env=env2)
            self.assertEqual(v.returncode, 0, v.stdout+v.stderr)
            payload = json.loads(v.stdout)
            self.assertTrue(payload["ok"])
            self.assertTrue(payload["signature_verified"])
            self.assertGreaterEqual(payload["checked_files"], 3)

            # tamper a file
            (out/"cover_letter.md").write_text("tampered\n")
            v2 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_bundle.py"), str(out)],
                                capture_output=True, text=True, env=env2)
            self.assertNotEqual(v2.returncode, 0)
            p2 = json.loads(v2.stdout)
            self.assertFalse(p2["ok"])
            self.assertTrue(any("hash_mismatch" in e for e in p2["errors"]))

    def test_require_signature_fails_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # make minimal manifest
            (root/"a.txt").write_text("hi\n")
            import hashlib
            h = hashlib.sha256((root/"a.txt").read_bytes()).hexdigest()
            (root/"MANIFEST.sha256").write_text(f"{h}  a.txt\n")
            env = os.environ.copy(); env["PYTHONPATH"]=str(SRC_DIR)
            v = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_bundle.py"), str(root),
                                "--require-signature"],
                               capture_output=True, text=True, env=env)
            self.assertNotEqual(v.returncode, 0)
            p = json.loads(v.stdout)
            self.assertIn("signature_missing", p["errors"])


if __name__ == "__main__":
    unittest.main()
