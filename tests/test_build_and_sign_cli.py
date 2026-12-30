"""Subprocess integration test for build_and_sign_dispute_packet.py and packet signature verification."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
CLI_PATH = SCRIPTS / "build_and_sign_dispute_packet.py"
SIG_MOD_PATH = SCRIPTS / "packet_signature.py"


def load_sig_mod():
    spec = importlib.util.spec_from_file_location("packet_signature", SIG_MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _openssl_has_ed25519() -> bool:
    exe = shutil.which("openssl")
    if not exe:
        return False
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "k.pem"
        p = subprocess.run([exe, "genpkey", "-algorithm", "ED25519", "-out", str(out)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return p.returncode == 0 and out.exists()


class TestBuildAndSignDisputePacketCli(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not _openssl_has_ed25519():
            raise unittest.SkipTest("openssl ED25519 not available")
        cls.sig_mod = load_sig_mod()

    def test_subprocess_build_seal_sign_and_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            work = Path(tmpdir)
            os.chmod(work, 0o700)

            priv_key = work / "keystone_ed25519.pem"
            subprocess.run(
                ["openssl", "genpkey", "-algorithm", "Ed25519", "-out", str(priv_key)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            os.chmod(priv_key, 0o600)

            packet_dir = work / "dispute_packets" / "dsp_2026_pa_ra1_0001"
            exhibit_rel = "exhibits/01_itemized_bill.txt"
            exhibit_path = packet_dir / exhibit_rel
            exhibit_path.parent.mkdir(parents=True, exist_ok=True)
            exhibit_path.write_bytes(b"CPT 74177 billed 2400.00\n")

            lines_json = work / "lines.json"
            lines_json.write_text(
                json.dumps(
                    [
                        {
                            "line_seq": 1,
                            "cpt_hcpcs": "74177",
                            "modifiers": ["26"],
                            "revenue_code": "0350",
                            "units": "1",
                            "unit_basis": "procedure",
                            "billed_amount_usd": "2400.00",
                            "benchmark": {
                                "source": "cms_mrf_cash",
                                "snapshot_sha256": "sha256:" + "a" * 64,
                                "published_at": "2026-10-01",
                                "npi_type2": "1234567890",
                                "amount_usd": "1150.00",
                                "percentile_50_usd": "1100.00",
                            },
                            "edits": {
                                "ncci_ptp_conflict": False,
                                "duplicate_suspected": False,
                                "unit_mismatch_quarantined": False,
                            },
                        }
                    ]
                ),
                encoding="utf-8",
            )

            exhibits_json = work / "exhibits.json"
            exhibits_json.write_text(
                json.dumps(
                    [
                        {
                            "exhibit_id": "EX-01",
                            "relpath": exhibit_rel,
                            "role": "source_invoice",
                            "redaction_state": "scrubbed_pii_hmac",
                        }
                    ]
                ),
                encoding="utf-8",
            )

            receipt_path = work / "receipt.json"
            env = dict(os.environ)
            existing_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = f"{SCRIPTS}:{existing_pp}" if existing_pp else str(SCRIPTS)

            proc = subprocess.run(
                [
                    sys.executable,
                    str(CLI_PATH),
                    "--packet-id",
                    "dsp_2026_pa_ra1_0001",
                    "--packet-dir",
                    str(packet_dir),
                    "--lines-json",
                    str(lines_json),
                    "--created-at-utc",
                    "2026-12-30T12:50:00Z",
                    "--ledger-prev-hash",
                    "sha256:" + "0" * 64,
                    "--npi-type2",
                    "1234567890",
                    "--facility-token",
                    "hmac_sha256:facility_demo",
                    "--service-start",
                    "2026-11-10",
                    "--service-end",
                    "2026-11-10",
                    "--gfe-total-usd",
                    "1200.00",
                    "--exhibits-json",
                    str(exhibits_json),
                    "--signing-key",
                    str(priv_key),
                    "--key-id",
                    "keystone-ed25519-v1",
                    "--summary-json-out",
                    str(receipt_path),
                ],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr + "\n" + proc.stdout)
            self.assertTrue(receipt_path.is_file())

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["packet_id"], "dsp_2026_pa_ra1_0001")
            self.assertEqual(receipt["flagged_line_count"], 1)
            self.assertTrue(receipt["gfe_ppdr_eligible"])
            self.assertTrue(receipt["packet_root_sha256"].startswith("sha256:"))

            verify = self.sig_mod.verify_packet_manifest_signature
            self.assertTrue(verify(packet_dir))

            sig_doc = json.loads((packet_dir / "packet_manifest.sig.json").read_text(encoding="utf-8"))
            self.assertTrue(verify(packet_dir, trusted_public_key_pem_b64=sig_doc["public_key_pem_b64"]))

            manifest_lines = (packet_dir / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
            self.assertGreaterEqual(len(manifest_lines), 3)
            for line in manifest_lines:
                digest, rel = line.split("  ", 1)
                actual = hashlib.sha256((packet_dir / rel).read_bytes()).hexdigest()
                self.assertEqual(digest, actual)

            # Tampering breaks verification
            exhibit_path.write_bytes(b"CPT 74177 billed 9999.00\n")
            manifest_doc = json.loads((packet_dir / "packet_manifest.json").read_text(encoding="utf-8"))
            manifest_doc["packet_root_sha256"] = "sha256:" + "f" * 64
            (packet_dir / "packet_manifest.json").write_text(
                json.dumps(manifest_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            self.assertFalse(verify(packet_dir))


if __name__ == "__main__":
    unittest.main()
