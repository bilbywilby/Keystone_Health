import inspect
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit import dispute_packet as dp  # noqa: E402


class ApiParityContractTests(unittest.TestCase):
    def test_compile_signatures_retain_ncci_and_summary_params(self) -> None:
        p = inspect.signature(dp.compile_from_audit_report).parameters
        self.assertIn("ncci_db_path", p)
        self.assertIn("ncci_setting", p)
        p2 = inspect.signature(dp.compile_dispute_packet).parameters
        self.assertIn("ncci_summary", p2)

    def test_bundle_writer_signature_retains_signing_params(self) -> None:
        p = inspect.signature(dp.write_dispute_packet_bundle).parameters
        self.assertIn("signing_seed_hex", p)
        self.assertIn("signing_key_id", p)

    def test_emit_cli_flags_present(self) -> None:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SRC_DIR)
        r = subprocess.run([sys.executable, str(ROOT_DIR / "scripts" / "emit_dispute_packet.py"), "--help"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0)
        for flag in ("--ncci-db", "--ncci-setting", "--sign-manifest-env", "--dos"):
            self.assertIn(flag, r.stdout)

    def test_missing_signing_seed_env_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(SRC_DIR)
            # minimal report
            report = Path(td) / "r.json"
            report.write_text('{"case_id":"C1","cpt_code":"99213","financial_summary":{"billed_amount":"100.00","mpfs_benchmark_amount":"80.00"}}')
            r = subprocess.run([sys.executable, str(ROOT_DIR / "scripts" / "emit_dispute_packet.py"), str(report),
                                "--out", str(Path(td)/"p.jsonl"), "--bundle-dir", str(out),
                                "--sign-manifest-env", "MISSING_SEED_ENV_XYZ"],
                               capture_output=True, text=True, env=env)
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(list(Path(out).glob("*.ed25519.json")))
            # no seed value leaked
            self.assertNotIn("MISSING_SEED_ENV_XYZ=", (r.stdout + r.stderr))


if __name__ == "__main__":
    unittest.main()
