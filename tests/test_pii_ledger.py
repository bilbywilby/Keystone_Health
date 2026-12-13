"""Tests for the PII scrubber and atomic JSONL audit ledger."""

from __future__ import annotations

import datetime as dt
import json
import os
import stat
import tempfile
import unittest
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from unittest import mock

from src.audit_types import AuditResult, AuditViolation, ClaimStatus
from src.pii_ledger import (
    AuditLedger,
    PIIScrubber,
    SaltPermissionError,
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


@dataclass(frozen=True)
class _LedgerSample:
    patient_name: str
    cpt_code: str
    amount: Decimal


class SaltTests(unittest.TestCase):
    def test_salt_creation_and_permission_enforcement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            salt_file = Path(tmp) / ".pa_audit_salt"
            salt_a = load_or_create_salt(
                salt_path=salt_file, env_var="NONEXISTENT_SALT_ENV"
            )
            self.assertEqual(stat.S_IMODE(salt_file.stat().st_mode), 0o600)

            salt_b = load_or_create_salt(
                salt_path=salt_file, env_var="NONEXISTENT_SALT_ENV"
            )
            self.assertEqual(salt_a, salt_b)

            os.chmod(salt_file, 0o644)
            with self.assertRaises(SaltPermissionError):
                load_or_create_salt(
                    salt_path=salt_file, env_var="NONEXISTENT_SALT_ENV"
                )

    def test_environment_salt_is_preferred(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"PA_AUDIT_PII_SALT": "e" * 32}):
                salt = load_or_create_salt(Path(tmp) / "unused.salt")
        self.assertEqual(salt, b"e" * 32)

    def test_missing_salt_without_create_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                load_or_create_salt(
                    Path(tmp) / "missing.salt", create_if_missing=False
                )

    def test_symlinked_salt_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real.salt"
            real.write_bytes(b"k" * 32)
            os.chmod(real, 0o600)
            link = Path(tmp) / "link.salt"
            os.symlink(real, link)
            with self.assertRaises(SaltPermissionError):
                load_or_create_salt(link)

    def test_short_salt_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            PIIScrubber(salt=b"short")


class ScrubberTests(unittest.TestCase):
    def test_token_length_bounds(self) -> None:
        for bad in (7, 65):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    PIIScrubber(SALT, token_length=bad)
        token = PIIScrubber(SALT, token_length=8).tokenize("abc")
        self.assertEqual(len(token.rsplit("tok_", 1)[1]), 8)

    def test_tokenize_is_deterministic_and_domain_separated(self) -> None:
        scrubber = PIIScrubber(SALT)
        first = scrubber.tokenize("ABC123", field_name="patient")
        second = scrubber.tokenize("  ABC123  ", field_name="patient")
        other_domain = scrubber.tokenize("ABC123", field_name="provider")
        self.assertEqual(first, second)
        self.assertNotEqual(first, other_domain)
        self.assertTrue(first.startswith("tok_"))
        self.assertEqual(scrubber.tokenize(""), "")
        self.assertEqual(scrubber.tokenize(None), "")

    def test_scrubber_determinism_and_nested_structures(self) -> None:
        scrubber = PIIScrubber(salt=SALT)
        claim_a = {
            "claim_id": "CLM-994821",
            "patient_name": "Jordan Vance",
            "dob": "1985-04-12",
            "cpt_code": "99214",
            "billed_amount": 240.00,
            "lines": [
                {"line_no": 1, "member_id": "MEM-112233", "modifier": "25"}
            ],
        }
        claim_b = {
            "claim_id": "CLM-994821",
            "patient_name": "Jordan Vance",
            "dob": "1985-04-12",
            "cpt_code": "99214",
            "billed_amount": 240.00,
            "lines": [
                {"line_no": 1, "member_id": "MEM-112233", "modifier": "25"}
            ],
        }

        scrubbed_a = scrubber.scrub_value(claim_a)
        scrubbed_b = scrubber.scrub_value(claim_b)

        self.assertEqual(scrubbed_a, scrubbed_b)
        encoded = json.dumps(scrubbed_a)
        self.assertNotIn("Jordan Vance", encoded)
        self.assertNotIn("1985-04-12", encoded)
        self.assertNotIn("CLM-994821", encoded)
        self.assertNotIn("MEM-112233", json.dumps(scrubbed_a["lines"]))
        self.assertEqual(scrubbed_a["cpt_code"], "99214")
        self.assertEqual(scrubbed_a["billed_amount"], 240.00)

    def test_scrub_value_handles_tuples_dataclasses_and_enums(self) -> None:
        scrubber = PIIScrubber(SALT)
        sample = _LedgerSample(
            patient_name="Jane Doe", cpt_code="99214", amount=Decimal("1.23")
        )
        scrubbed = scrubber.scrub_value(
            {"items": (sample,), "status": ClaimStatus.PASS}
        )
        self.assertEqual(scrubbed["items"][0]["cpt_code"], "99214")
        self.assertEqual(scrubbed["items"][0]["amount"], Decimal("1.23"))
        self.assertTrue(
            scrubbed["items"][0]["patient_name"].startswith("tok_")
        )
        self.assertEqual(scrubbed["status"], "PASS")

    def test_custom_pii_fields(self) -> None:
        scrubber = PIIScrubber(SALT, pii_fields=frozenset({"custom_id"}))
        out = scrubber.scrub_value({"custom_id": "X-1", "patient_name": "Jane"})
        self.assertTrue(out["custom_id"].startswith("tok_"))
        self.assertEqual(out["patient_name"], "Jane")


class AuditLedgerTests(unittest.TestCase):
    def test_ledger_append_and_reload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger_file = Path(tmp) / "audit_ledger.jsonl"
            scrubber = PIIScrubber(salt=SALT)
            ledger = AuditLedger(ledger_path=ledger_file, scrubber=scrubber)

            raw_record = {
                "claim_id": "CLM-777",
                "patient_name": "Alex Mercer",
                "risk_flag": "CRITICAL_OVERCHARGE",
            }
            appended = ledger.append_record(
                raw_record,
                audit_id="aud_001",
                timestamp="2026-12-13T00:00:00+00:00",
            )

            self.assertEqual(appended["audit_id"], "aud_001")
            self.assertEqual(appended["payload"]["risk_flag"], "CRITICAL_OVERCHARGE")
            self.assertNotIn("Alex Mercer", ledger_file.read_text(encoding="utf-8"))
            self.assertEqual(stat.S_IMODE(ledger_file.stat().st_mode), 0o600)

            reloaded = AuditLedger(ledger_path=ledger_file, scrubber=scrubber)
            self.assertEqual(len(reloaded.read_all()), 1)
            self.assertEqual(reloaded.read_all()[0]["audit_id"], "aud_001")

    def test_audit_id_is_deterministic_when_omitted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.jsonl"
            ledger = AuditLedger(path, PIIScrubber(SALT))
            first = ledger.append_record({"x": 1}, timestamp="t")
            second = ledger.append_record({"x": 1}, timestamp="t")
            self.assertEqual(first["audit_id"], second["audit_id"])

    def test_malformed_jsonl_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.jsonl"
            path.write_text("{not json}\n", encoding="utf-8")
            os.chmod(path, 0o600)
            with self.assertRaises(ValueError):
                AuditLedger(path, PIIScrubber(SALT))


class LedgerRecordTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scrubber = PIIScrubber(SALT)

    def test_rule_fields_preserved_and_identifiers_scrubbed(self) -> None:
        record = audit_result_to_ledger_record(
            make_result(),
            scrubber=self.scrubber,
            extra_metadata={"patient_name": "Jane Doe", "count": 2},
            recorded_at=FIXED_TS,
        )
        self.assertTrue(record["claim_id"].startswith("tok_"))
        self.assertEqual(record["status"], "FLAGGED")
        self.assertEqual(record["recorded_at"], FIXED_TS.isoformat())
        self.assertEqual(record["fmv_amount"], "101.20")
        self.assertEqual(record["variance_ratio"], "1.1364")
        self.assertEqual(record["variance_pct"], "13.64")
        self.assertEqual(record["violations"][0]["rule_id"], "PA_SOL_4YR")
        self.assertEqual(
            record["violations"][0]["citation"], "42 Pa.C.S. § 5525(a)"
        )
        self.assertTrue(
            record["metadata"]["patient_name"].startswith("tok_")
        )
        self.assertEqual(record["metadata"]["count"], 2)

    def test_record_is_deterministic_with_fixed_timestamp(self) -> None:
        first = audit_result_to_ledger_record(make_result(), recorded_at=FIXED_TS)
        second = audit_result_to_ledger_record(make_result(), recorded_at=FIXED_TS)
        self.assertEqual(first, second)


class JsonlWriterTests(unittest.TestCase):
    def test_write_creates_private_dir_and_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "ledger.jsonl"
            path = write_audit_ledger_jsonl(
                target,
                [make_result(), make_result(claim_id="CLM-2")],
                recorded_at=FIXED_TS,
            )
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            for line in lines:
                json.loads(line)

    def test_append_preserves_existing_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ledger.jsonl"
            write_audit_ledger_jsonl(target, [make_result()], recorded_at=FIXED_TS)
            append_audit_ledger_jsonl(
                target, [make_result(claim_id="CLM-2")], recorded_at=FIXED_TS
            )
            lines = target.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_exact_decimal_strings_in_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ledger.jsonl"
            write_audit_ledger_jsonl(target, [make_result()], recorded_at=FIXED_TS)
            line = target.read_text(encoding="utf-8").strip()
            self.assertIn('"fmv_amount":"101.20"', line)
            self.assertIn('"variance_pct":"13.64"', line)


if __name__ == "__main__":
    unittest.main()
