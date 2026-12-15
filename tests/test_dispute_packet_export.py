"""Tests for dispute packet auto-export."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from src.dispute_packet_export import build_claim_packet, render_claim_markdown, write_dispute_packet


class TestDisputePacketExport(unittest.TestCase):
    def _sample_claim(self) -> dict:
        return {
            "claim_id": "CLM-001",
            "status": "FLAGGED",
            "collector_track": "THIRD_PARTY",
            "findings": [
                {
                    "rule_id": "PA-SOL-5525",
                    "severity": "HIGH",
                    "message": "Claim appears time-barred under 42 Pa.C.S. § 5525(a).",
                    "citation": "42 Pa.C.S. § 5525(a)",
                },
                {
                    "rule_id": "FDCPA-1692G-B",
                    "severity": "CRITICAL",
                    "message": "Validation notice missing required elements.",
                    "citation": "15 U.S.C. § 1692g",
                },
            ],
        }

    def test_build_packet_shape(self) -> None:
        packet = build_claim_packet(self._sample_claim(), as_of="2026-12-15")
        self.assertEqual(packet["packet_type"], "keystone_dispute_packet")
        self.assertEqual(packet["claim_id"], "CLM-001")
        self.assertEqual(packet["finding_count"], 2)
        self.assertEqual(len(packet["findings"]), 2)

    def test_render_markdown_contains_findings(self) -> None:
        md = render_claim_markdown(self._sample_claim(), as_of="2026-12-15")
        self.assertIn("CLM-001", md)
        self.assertIn("PA-SOL-5525", md)
        self.assertIn("FDCPA-1692G-B", md)
        self.assertIn("not legal advice", md.lower())

    def test_write_packet_creates_files(self) -> None:
        packet = build_claim_packet(self._sample_claim(), as_of="2026-12-15")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "packets"
            packet_dir = write_dispute_packet(packet, out, force=False)
            self.assertTrue(packet_dir.exists())
            self.assertTrue((packet_dir / "manifest.json").exists())
            self.assertTrue((packet_dir / "summary.json").exists())
            self.assertTrue((packet_dir / "report.md").exists())
            self.assertTrue((packet_dir / "checklist.md").exists())
            manifest = json.loads((packet_dir / "manifest.json").read_text())
            names = {f["name"] for f in manifest["files"]}
            self.assertEqual(names, {"summary.json", "report.md", "checklist.md"})
            # files are 0600 on posix
            if os.name == "posix":
                mode = (packet_dir / "summary.json").stat().st_mode & 0o777
                self.assertEqual(mode, 0o600)

    def test_refuses_overwrite_without_force(self) -> None:
        packet = build_claim_packet(self._sample_claim(), as_of="2026-12-15")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "packets"
            write_dispute_packet(packet, out, force=False)
            with self.assertRaises(Exception):
                write_dispute_packet(packet, out, force=False)

    def test_force_overwrites(self) -> None:
        packet = build_claim_packet(self._sample_claim(), as_of="2026-12-15")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "packets"
            write_dispute_packet(packet, out, force=False)
            write_dispute_packet(packet, out, force=True)  # should not raise

    def test_summary_matches_schema_envelope(self) -> None:
        # Hand-rolled envelope check (stdlib-only) against schema/dispute_packet.schema.json contract.
        schema_path = Path(__file__).resolve().parents[1] / "schema" / "dispute_packet.schema.json"
        schema = json.loads(schema_path.read_text())
        packet = build_claim_packet(self._sample_claim(), as_of="2026-12-15")
        with tempfile.TemporaryDirectory() as td:
            packet_dir = write_dispute_packet(packet, td, force=False)
            summary = json.loads((packet_dir / "summary.json").read_text())

        for req in schema["required"]:
            self.assertIn(req, summary)
        self.assertEqual(summary["packet_type"], "keystone_dispute_packet")
        self.assertIn(summary["packet_kind"], schema["properties"]["packet_kind"]["enum"])
        self.assertIn(summary["engine"], schema["properties"]["engine"]["enum"])
        self.assertIn(summary["packet_spec_version"], schema["properties"]["packet_spec_version"]["enum"])
        # pairing rule
        self.assertEqual(summary["packet_kind"], "full_audit_packet")
        self.assertEqual(summary["engine"], "python-full")
        self.assertIsInstance(summary["pii_included"], bool) if "pii_included" in summary else None
        self.assertIsInstance(summary["findings"], list)

    def test_android_on_device_envelope_contract(self) -> None:
        # Cross-emitter contract: Android emitter produces this envelope shape.
        schema_path = Path(__file__).resolve().parents[1] / "schema" / "dispute_packet.schema.json"
        schema = json.loads(schema_path.read_text())
        android_packet = {
            "packet_type": "keystone_dispute_packet",
            "packet_kind": "on_device_check_summary",
            "schema_version": "1.0",
            "packet_spec_version": "1",
            "generated_at": "2026-12-15T00:00:00Z",
            "source": "android_local_check",
            "engine": "android-local",
            "kind": "gfe_check",
            "pii_included": False,
            "fields": {"gfe": "100.00", "billed": "150.00"},
            "disclaimer": "Informational only. Not legal advice. Verify dates, amounts, and eligibility before sending any dispute."
        }
        for req in schema["required"]:
            self.assertIn(req, android_packet)
        self.assertEqual(android_packet["packet_kind"], "on_device_check_summary")
        self.assertEqual(android_packet["engine"], "android-local")
        self.assertIn(android_packet["packet_spec_version"], schema["properties"]["packet_spec_version"]["enum"])
        self.assertFalse(android_packet["pii_included"])
        self.assertTrue(all(isinstance(k, str) and isinstance(v, str) for k, v in android_packet["fields"].items()))

    def test_manifest_hashes_verify_written_files(self) -> None:
        packet = build_claim_packet(self._sample_claim(), as_of="2026-12-15")
        with tempfile.TemporaryDirectory() as td:
            packet_dir = write_dispute_packet(packet, td, force=False)
            manifest = json.loads((packet_dir / "manifest.json").read_text())
            for entry in manifest["files"]:
                name = entry["name"]
                p = packet_dir / name
                self.assertTrue(p.exists(), name)
                data = p.read_bytes()
                self.assertEqual(entry["bytes"], len(data), name)
                self.assertEqual(entry["sha256"], hashlib.sha256(data).hexdigest(), name)

    def test_permissions_are_restrictive(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX permissions only")
        packet = build_claim_packet(self._sample_claim(), as_of="2026-12-15")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "packets"
            packet_dir = write_dispute_packet(packet, out, force=False)
            self.assertEqual(packet_dir.stat().st_mode & 0o777, 0o700)
            for name in ("summary.json", "report.md", "checklist.md", "manifest.json"):
                self.assertEqual((packet_dir / name).stat().st_mode & 0o777, 0o600)

    def test_audit_finding_adapter_handles_object(self) -> None:
        from types import SimpleNamespace
        f = SimpleNamespace(rule_id="R1", severity=SimpleNamespace(value="HIGH"), summary="S", statute="CIT", template_code=SimpleNamespace(value="TPL"))
        d = __import__("src.dispute_packet_export", fromlist=["audit_finding_to_packet_dict"]).audit_finding_to_packet_dict(f)
        self.assertEqual(d["rule_id"], "R1")
        self.assertEqual(d["severity"], "HIGH")
        self.assertEqual(d["message"], "S")
        self.assertEqual(d["citation"], "CIT")
        self.assertEqual(d["template_code"], "TPL")

    def test_evidence_packet_assemble_and_verify(self) -> None:
        from src.dispute_packet_export import assemble_evidence_packet, recompute_evidence_packet_digest, verify_evidence_packet
        packet = assemble_evidence_packet([
            {"role": "bill", "file": "bill.pdf", "sha256": "a" * 64},
            {"role": "eob", "file": "eob.pdf", "sha256": "b" * 64, "intake_utc": "2026-12-15T00:00:00Z"},
        ])
        self.assertEqual(packet["packet_type"], "keystone_evidence_packet")
        self.assertEqual(packet["packet_spec_version"], "1")
        self.assertTrue(verify_evidence_packet(packet))
        self.assertEqual(recompute_evidence_packet_digest(packet), packet["packet_sha256"])
        bad = dict(packet)
        bad["documents"] = list(packet["documents"]) + [{"role":"other","file":"x","sha256":"c"*64}]
        self.assertFalse(verify_evidence_packet(bad))
