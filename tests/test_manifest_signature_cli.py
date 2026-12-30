import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"

SEED_HEX = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"  # RFC8032 vector 2


class ManifestSignatureCliTests(unittest.TestCase):
    def test_emit_bundle_signs_and_verify_cli_accepts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = root / "r.json"
            report.write_text(json.dumps({
                "case_id": "C1", "date_of_service": "2026-11-15", "cpt_code": "99213",
                "financial_summary": {"billed_amount": "100.00", "mpfs_benchmark_amount": "80.00"}
            }))
            out = root / "bundle"
            env = os.environ.copy(); env["PYTHONPATH"] = str(SRC_DIR)
            env["TEST_SIGN_SEED"] = SEED_HEX
            r = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"emit_dispute_packet.py"), str(report),
                                "--bundle-dir", str(out), "--patient-id","p","--claim-id","c",
                                "--sign-manifest-env","TEST_SIGN_SEED","--signing-key-id","k-2026"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            sig = out / "MANIFEST.sha256.ed25519.json"
            self.assertTrue(sig.exists())
            payload = json.loads(sig.read_text())
            self.assertEqual(payload.get("key_id"), "k-2026")

            # verify script ok
            r2 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_manifest_signature.py"),
                                 "--manifest", str(out/"MANIFEST.sha256"), "--signature", str(sig),
                                 "--expected-key-id","k-2026"],
                                capture_output=True, text=True, env=env)
            self.assertEqual(r2.returncode, 0, r2.stdout+r2.stderr)
            self.assertTrue(json.loads(r2.stdout)["ok"])

            # wrong key id fails
            r3 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_manifest_signature.py"),
                                 "--manifest", str(out/"MANIFEST.sha256"), "--signature", str(sig),
                                 "--expected-key-id","k-2027"],
                                capture_output=True, text=True, env=env)
            self.assertNotEqual(r3.returncode, 0)
            self.assertFalse(json.loads(r3.stdout)["ok"])

            # tamper manifest fails
            manifest = out/"MANIFEST.sha256"
            manifest.write_text(manifest.read_text() + "tamper\n")
            r4 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_manifest_signature.py"),
                                 "--manifest", str(manifest), "--signature", str(sig)],
                                capture_output=True, text=True, env=env)
            self.assertNotEqual(r4.returncode, 0)


if __name__ == "__main__":
    unittest.main()
