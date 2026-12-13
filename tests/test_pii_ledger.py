"""Tests for the PII scrubber and atomic JSONL audit ledger."""

from __future__ import annotations

import datetime as dt
import json
import os
import stat
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from src.audit_types import AuditResult, AuditViolation, ClaimStatus
from src.pii_ledger import (
    PIIScrubber,
    append_audit_ledger_jsonl,
    audit_result_to_ledger_record,
    load_or_create_salt,
    write_audit_ledger_jsonl,
)

SALT = b"s" * 32
FIXED_TS = dt.datetime(2026, 12, 13, 12, 0, tzinfo=dt.timezone.utc)


def make_result(**overrides: object) -> AuditResult:
    values: dict[str, object] = {
        "claim_id": "CLM-2026-001",
        "status": ClaimStatus.FLAGGED,
        "fmv_amount": Decimal("101.20"),
        "variance_ratio": Decimal("1.1364"),
        "variance_pct": Decimal("13.64"),
        "violations": [
            AuditViolation(
                "PA_SOL_4YR",
                "42 Pa.C.S. § 5525(a)",
                "HIGH",
                "Service date exceeds the 4-year window.",
            )
        ],
    }
    values.update(overrides)
    return AuditResult(**values)  # type: ignore[arg-type]


class ScrubberTests(unittest.TestCase):
    def test_salt_minimum_length(self) -> None:
        with self.assertRaises(ValueError):
            PIIScrubber(b"x" * 31)
        self.assertEqual(PIIScrubber(SALT).fp_len, 16)

    def test_fp_len_bounds(self) -> None:
        for bad in (7, 65):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    PIIScrubber(SALT, fp_len=bad)
        self.assertEqual(len(PIIScrubber(SALT, fp_len=8).token("abc").rsplit("_", 1)[1]), 8)
        self.assertEqual(len(PIIScrubber(SALT, fp_len=64).token("abc").rsplit("_", 1)[1]), 64)

    def test_token_is_deterministic_and_domain_separated(self) -> None:
        scrubber = PIIScrubber(SALT)
        first = scrubber.token("ABC123", domain="patient")
        second = scrubber.token("  ABC123  ", domain="patient")
        other_domain = scrubber.token("ABC123", domain="provider")
        self.assertEqual(first, second)
        self.assertNotEqual(first, other_domain)
        self.assertTrue(first.startswith("tok_patient_"))
        self.assertEqual(scrubber.token(""), "")
        self.assertEqual(scrubber.token(None), "")

    def test_scrub_value_recurses_and_preserves_non_pii(self) -> None:
        scrubber = PIIScrubber(SALT)
        payload = {
            "patient_name": "Jane Doe",
            "nested": {"member_id": "M-1", "amount": Decimal("1.23")},
            "items": [{"ssn": "123-45-6789"}],
            "status": ClaimStatus.PASS,
            "count": 2,
            "nothing": None,
        }
        out = scrubber.scrub_value(payload)
        self.assertTrue(out["patient_name"].startswith("tok_patient_name_"))
        self.assertTrue(out["nested"]["member_id"].startswith("tok_member_id_"))
        self.assertEqual(out["nested"]["amount"], Decimal("1.23"))
        self.assertTrue(out["items"][0]["ssn"].startswith("tok_ssn_"))
        self.assertEqual(out["status"], "PASS")
        self.assertEqual(out["count"], 2)
        self.assertIsNone(out["nothing"])

    def test_custom_sensitive_fields(self) -> None:
        scrubber = PIIScrubber(SALT, sensitive_fields=["custom_id"])
        out = scrubber.scrub_value({"custom_id": {"inner": "value"}})
        self.assertTrue(out["custom_id"].startswith("tok_custom_id_"))


class LedgerRecordTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scrubber = PIIScrubber(SALT)

    def test_rule_fields_preserved_and_identifiers_scrubbed(self) -> None:
        record = audit_result_to_ledger_record(
            make_result(),
            scrubber=self.scrubber,
            extra_metadata={"patient_name": "Jane Doe", "note": "hello", "count": 2},
            recorded_at=FIXED_TS,
        )
        self.assertTrue(record["claim_id"].startswith("tok_claim_id_"))
        self.assertEqual(record["status"], "FLAGGED")
        self.assertEqual(record["recorded_at"], FIXED_TS.isoformat())
        self.assertEqual(record["fmv_amount"], "101.20")
        self.assertEqual(record["variance_ratio"], "1.1364")
        self.assertEqual(record["variance_pct"], "13.64")
        self.assertEqual(record["violations"][0]["rule_id"], "PA_SOL_4YR")
        self.assertEqual(
            record["violations"][0]["citation"], "42 Pa.C.S. § 5525(a)"
        )
        self.assertIn("4-year window", record["violations"][0]["message"])
        self.assertTrue(record["metadata"]["patient_name"].startswith("tok_patient_name_"))
        self.assertTrue(record["metadata"]["note"].startswith("tok_note_"))
        self.assertEqual(record["metadata"]["count"], 2)

    def test_record_is_deterministic_with_fixed_timestamp(self) -> None:
        first = audit_result_to_ledger_record(make_result(), recorded_at=FIXED_TS)
        second = audit_result_to_ledger_record(make_result(), recorded_at=FIXED_TS)
        self.assertEqual(first, second)

    def test_without_scrubber_keeps_raw_claim_id(self) -> None:
        record = audit_result_to_ledger_record(make_result(), recorded_at=FIXED_TS)
        self.assertEqual(record["claim_id"], "CLM-2026-001")


class LedgerWriteTests(unittest.TestCase):
    def test_write_creates_private_dir_and_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "ledger.jsonl"
            path = write_audit_ledger_jsonl(target, [make_result(), make_result(claim_id="CLM-2")], recorded_at=FIXED_TS)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            for line in lines:
                json.loads(line)
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_write_replaces_existing_content_atomically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ledger.jsonl"
            target.write_text("old\n", encoding="utf-8")
            os.chmod(target, 0o600)
            write_audit_ledger_jsonl(target, [make_result()], recorded_at=FIXED_TS)
            content = target.read_text(encoding="utf-8")
            self.assertNotIn("old", content)
            self.assertEqual(len(content.splitlines()), 1)

    def test_append_preserves_existing_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ledger.jsonl"
            write_audit_ledger_jsonl(target, [make_result()], recorded_at=FIXED_TS)
            append_audit_ledger_jsonl(target, [make_result(claim_id="CLM-2")], recorded_at=FIXED_TS)
            lines = target.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_append_creates_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ledger.jsonl"
            append_audit_ledger_jsonl(target, [make_result()], recorded_at=FIXED_TS)
            self.assertTrue(target.is_file())
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            self.assertEqual(len(target.read_text(encoding="utf-8").splitlines()), 1)

    def test_exact_decimal_strings_in_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ledger.jsonl"
            write_audit_ledger_jsonl(target, [make_result()], recorded_at=FIXED_TS)
            line = target.read_text(encoding="utf-8").strip()
            self.assertIn('"fmv_amount":"101.20"', line)
            self.assertIn('"variance_pct":"13.64"', line)


class SaltTests(unittest.TestCase):
    def test_environment_salt_is_preferred(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"PA_AUDIT_HMAC_SALT": "e" * 32}):
                salt = load_or_create_salt(Path(tmp) / "unused.salt")
        self.assertEqual(salt, b"e" * 32)

    def test_existing_salt_file_requires_private_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            salt_path = Path(tmp) / "audit.salt"
            salt_path.write_bytes(b"k" * 32)
            os.chmod(salt_path, 0o644)
            with self.assertRaises(ValueError):
                load_or_create_salt(salt_path)
            os.chmod(salt_path, 0o600)
            self.assertEqual(load_or_create_salt(salt_path), b"k" * 32)

    def test_create_if_missing_writes_private_salt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            salt_path = Path(tmp) / "sub" / "audit.salt"
            created = load_or_create_salt(salt_path, create_if_missing=True)
            self.assertGreaterEqual(len(created), 32)
            self.assertEqual(stat.S_IMODE(salt_path.stat().st_mode), 0o600)
            self.assertEqual(load_or_create_salt(salt_path), created)

    def test_symlinked_salt_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real.salt"
            real.write_bytes(b"k" * 32)
            os.chmod(real, 0o600)
            link = Path(tmp) / "link.salt"
            os.symlink(real, link)
            with self.assertRaises(ValueError):
                load_or_create_salt(link)

    def test_missing_salt_without_create_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                load_or_create_salt(Path(tmp) / "missing.salt")


if __name__ == "__main__":
    unittest.main()
