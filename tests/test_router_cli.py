import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.router_cli import (
    build_audit_record,
    main,
    sha256_file,
    verify_sha256_manifest,
    write_jsonl_ledger,
    write_sha256_manifest,
)


class TestRouterCliAndManifest(unittest.TestCase):
    """Tests for JSONL audit serialization, CLI routing, and SHA-256 manifest verification."""

    def test_build_audit_record_is_deterministic_and_embeds_sha256(self):
        facts = {
            "fundingType": "self_funded",
            "issuingStateCode": "pa",
            "grandfatheredStatus": "non_grandfathered",
            "denialBasis": "clinical",
            "internalAppealExhausted": True,
        }
        rec1 = build_audit_record(facts, case_id="CASE-001", recorded_at="2026-12-15T00:00:00Z")
        rec2 = build_audit_record(facts, case_id="CASE-001", recorded_at="2026-12-15T00:00:00Z")

        self.assertEqual(rec1, rec2)
        self.assertEqual(len(rec1["recordSha256"]), 64)
        self.assertEqual(rec1["facts"]["issuingStateCode"], "PA")
        self.assertEqual(rec1["tracks"]["FEDERAL_EXTERNAL_REVIEW"], "Applicable")
        self.assertEqual(rec1["tracks"]["STATE_EXTERNAL_REVIEW"], "Excluded")

    def test_cli_route_and_manifest_verify_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / "audit.jsonl"
            manifest = root / "MANIFEST.sha256"

            inline_facts = json.dumps(
                {
                    "market": "MEDICAID",
                    "managedCare": True,
                    "issuingStateCode": "PA",
                }
            )
            stdout_buf = io.StringIO()
            with patch("sys.stdout", stdout_buf):
                rc = main(
                    [
                        "route",
                        "--json",
                        inline_facts,
                        "--case-id",
                        "MC-42",
                        "--recorded-at",
                        "2026-12-15T02:00:00Z",
                        "--ledger",
                        str(ledger),
                        "--manifest",
                        str(manifest),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertEqual(ledger.stat().st_mode & 0o777, 0o600)
            self.assertEqual(manifest.stat().st_mode & 0o777, 0o600)

            emitted = json.loads(stdout_buf.getvalue().strip())
            self.assertEqual(emitted["caseId"], "MC-42")
            self.assertEqual(emitted["tracks"]["MEDICAID_EXTERNAL_GRIEVANCE"], "Applicable")
            self.assertEqual(emitted["tracks"]["STATE_FAIR_HEARING"], "Applicable")

            ok, errors = verify_sha256_manifest(manifest, base_dir=root)
            self.assertTrue(ok, errors)

            ledger.write_text(ledger.read_text(encoding="utf-8") + "tamper\n", encoding="utf-8")
            ok_after, errors_after = verify_sha256_manifest(manifest, base_dir=root)
            self.assertFalse(ok_after)
            self.assertTrue(any("digest mismatch" in err for err in errors_after))

    def test_cli_batch_and_append_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch_in = root / "cases.json"
            ledger = root / "batch.jsonl"
            manifest = root / "MANIFEST.sha256"

            batch_in.write_text(
                json.dumps(
                    [
                        {
                            "caseId": "C-1",
                            "market": "COMMERCIAL_PID",
                            "fundingType": "FULLY_INSURED",
                            "issuingStateCode": "PA",
                            "internalAppealExhausted": True,
                            "denialBasis": "CLINICAL",
                        },
                        {
                            "caseId": "C-2",
                            "market": "COMMERCIAL_PID",
                            "fundingType": "FULLY_INSURED",
                            "issuingStateCode": "NY",
                            "internalAppealExhausted": True,
                            "denialBasis": "CLINICAL",
                        },
                    ]
                ),
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            with patch("sys.stdout", stdout_buf):
                rc = main(
                    [
                        "batch",
                        "--input",
                        str(batch_in),
                        "--output",
                        str(ledger),
                        "--recorded-at",
                        "2026-12-15T02:05:00Z",
                        "--manifest",
                        str(manifest),
                    ]
                )
            self.assertEqual(rc, 0)

            lines = ledger.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            first = json.loads(lines[0])
            second = json.loads(lines[1])
            self.assertEqual(first["tracks"]["STATE_EXTERNAL_REVIEW"], "Applicable")
            self.assertEqual(second["tracks"]["STATE_EXTERNAL_REVIEW"], "Excluded")

            verify_out = io.StringIO()
            with patch("sys.stdout", verify_out):
                v_rc = main(["manifest-verify", "--manifest", str(manifest), "--base-dir", str(root)])
            self.assertEqual(v_rc, 0)

    def test_refuses_symlink_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real_file = root / "real.jsonl"
            real_file.write_text("", encoding="utf-8")
            link_file = root / "link.jsonl"
            os.symlink(real_file, link_file)

            with self.assertRaises(ValueError):
                write_jsonl_ledger(link_file, [])

            manifest = root / "MANIFEST.sha256"
            with self.assertRaises(ValueError):
                write_sha256_manifest(manifest, [link_file], base_dir=root)

    def test_manifest_verifier_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            root.mkdir()
            outside = Path(tmp) / "outside.txt"
            outside.write_text("outside\n", encoding="utf-8")

            manifest = Path(tmp) / "MANIFEST.sha256"
            manifest.write_text(f"{sha256_file(outside)}  ../outside.txt\n", encoding="utf-8")

            ok, errors = verify_sha256_manifest(manifest, base_dir=root)

            self.assertFalse(ok)
            self.assertTrue(any("unsafe path" in err for err in errors), errors)


if __name__ == "__main__":
    unittest.main()
