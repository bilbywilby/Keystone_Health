"""CLI-level test for --export-packet-dir wiring."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestAuditReportCliPacketExport(unittest.TestCase):
    def test_export_packet_dir_writes_packets(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        fixture = repo / "fixtures" / "claims" / "expired_contract_claim.json"
        self.assertTrue(fixture.exists(), "fixture missing")

        env = os.environ.copy()
        # deterministic test key/salt (not production secrets)
        env["KEYSTONE_PII_HMAC_KEY"] = "0" * 64
        env["KEYSTONE_PII_HMAC_SALT"] = "1" * 64

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "packets"
            cmd = [
                sys.executable, "-m", "src.audit_report_cli",
                "-i", str(fixture),
                "--as-of", "2026-12-15",
                "--export-packet-dir", str(out),
                "--format", "json",
            ]
            proc = subprocess.run(cmd, cwd=str(repo), env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
            # at least one packet dir written
            dirs = [p for p in out.iterdir() if p.is_dir()]
            self.assertTrue(dirs, msg=f"no packet dirs in {out}: {list(out.iterdir()) if out.exists() else 'missing'}")
            packet = dirs[0]
            for name in ("summary.json", "report.md", "checklist.md", "manifest.json"):
                self.assertTrue((packet / name).exists(), name)
            summary = json.loads((packet / "summary.json").read_text())
            schema = json.loads((repo / "schema" / "dispute_packet.schema.json").read_text())
            for req in schema["required"]:
                self.assertIn(req, summary)
            self.assertEqual(summary["packet_type"], "keystone_dispute_packet")
            self.assertEqual(summary["packet_kind"], "full_audit_packet")
            self.assertEqual(summary["engine"], "python-full")
            self.assertEqual(summary["packet_spec_version"], "1")
            self.assertIn(summary["packet_kind"], schema["properties"]["packet_kind"]["enum"])
            self.assertIn(summary["engine"], schema["properties"]["engine"]["enum"])
            manifest = json.loads((packet / "manifest.json").read_text())
            names = {f["name"] for f in manifest["files"]}
            self.assertEqual(names, {"summary.json", "report.md", "checklist.md"})

    def test_no_export_without_flag(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        fixture = repo / "fixtures" / "claims" / "expired_contract_claim.json"
        env = os.environ.copy()
        env["KEYSTONE_PII_HMAC_KEY"] = "0" * 64
        env["KEYSTONE_PII_HMAC_SALT"] = "1" * 64
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "packets"
            cmd = [
                sys.executable, "-m", "src.audit_report_cli",
                "-i", str(fixture),
                "--as-of", "2026-12-15",
                "--format", "json",
            ]
            proc = subprocess.run(cmd, cwd=str(repo), env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
            self.assertFalse(out.exists())

    def test_packet_dir_preflight_blocks_before_audit(self) -> None:
        # Existing export target must trigger exit 5 preflight before claim load/audit.
        repo = Path(__file__).resolve().parents[1]
        env = os.environ.copy()
        env["KEYSTONE_PII_HMAC_KEY"] = "0" * 64
        env["KEYSTONE_PII_HMAC_SALT"] = "1" * 64
        with tempfile.TemporaryDirectory() as td:
            existing = Path(td) / "packets"
            existing.mkdir()  # existing target
            bad_input = Path(td) / "does-not-matter.json"  # would be input error if loaded
            cmd = [
                sys.executable, "-m", "src.audit_report_cli",
                "-i", str(bad_input),
                "--as-of", "2026-12-15",
                "--export-packet-dir", str(existing),
            ]
            proc = subprocess.run(cmd, cwd=str(repo), env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 5, msg=proc.stdout + "\n" + proc.stderr)
            self.assertIn("Refusing to overwrite", proc.stderr)
