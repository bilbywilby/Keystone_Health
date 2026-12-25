"""HMAC salt enforcement, SQLite idempotency and exact-Decimal ledger sums."""

import os
import sqlite3
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from src.ingestion_guards import ClaimRecord, IdempotentClaimLedger
from src.ledger_reader import LedgerValidationError, read_ledger_entries
from src.pii_ledger import (
    MIN_SALT_BYTES,
    PIIScrubber,
    SaltPermissionError,
    load_or_create_salt,
)
from src.router_cli import write_jsonl_ledger

SALT_ENV = "KEYSTONE_TEST_PII_SALT"


class SaltEnforcementTests(unittest.TestCase):
    def test_short_salt_is_rejected(self):
        with self.assertRaises(ValueError):
            PIIScrubber(salt=b"x" * (MIN_SALT_BYTES - 1))
        with mock.patch.dict(os.environ, {SALT_ENV: "short"}, clear=False):
            with self.assertRaises(ValueError):
                load_or_create_salt(env_var=SALT_ENV)

    def test_salt_file_permissions_are_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            salt_path = Path(tmp) / "salt"
            salt_path.write_bytes(b"a" * MIN_SALT_BYTES)
            os.chmod(salt_path, 0o644)
            with mock.patch.dict(os.environ, {SALT_ENV: ""}, clear=False):
                with self.assertRaises(SaltPermissionError):
                    load_or_create_salt(salt_path, env_var=SALT_ENV)
                os.chmod(salt_path, 0o600)
                self.assertEqual(
                    MIN_SALT_BYTES,
                    len(load_or_create_salt(salt_path, env_var=SALT_ENV)),
                )

    def test_symlinked_salt_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real_salt"
            real.write_bytes(b"b" * MIN_SALT_BYTES)
            os.chmod(real, 0o600)
            link = Path(tmp) / "salt_link"
            link.symlink_to(real)
            with mock.patch.dict(os.environ, {SALT_ENV: ""}, clear=False):
                with self.assertRaises(SaltPermissionError):
                    load_or_create_salt(link, env_var=SALT_ENV)

    def test_scrubber_is_deterministic_and_salt_scoped(self):
        value = "123-45-6789"
        first = PIIScrubber(salt=b"a" * MIN_SALT_BYTES)
        second = PIIScrubber(salt=b"b" * MIN_SALT_BYTES)
        self.assertEqual(
            first.tokenize(value, field_name="ssn"),
            first.tokenize(value, field_name="ssn"),
        )
        self.assertNotEqual(
            first.tokenize(value, field_name="ssn"),
            second.tokenize(value, field_name="ssn"),
        )
        self.assertNotIn(value, first.tokenize(value, field_name="ssn"))
        # Field scope is part of the token domain.
        self.assertNotEqual(
            first.tokenize(value, field_name="ssn"),
            first.tokenize(value, field_name="member_id"),
        )


class SqliteLedgerTests(unittest.TestCase):
    def _claim(self, claim_id="CLM-T-1", billed="1200.00"):
        return ClaimRecord(
            claim_id=claim_id,
            policy_id="POL-1",
            service_date="2026-01-05",
            provider_npi="1234567893",
            billed_amount=Decimal(billed),
        )

    def test_schema_created_and_ingest_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "ledger.db")
            record = self._claim()

            with IdempotentClaimLedger(db_path) as ledger:
                first = ledger.ingest_batch([record, record])
                second = ledger.ingest_batch([record])
                third = ledger.ingest_batch([self._claim(claim_id="CLM-T-2", billed="99.99")])

            self.assertEqual({"inserted": 1, "duplicates": 1}, first)
            self.assertEqual({"inserted": 0, "duplicates": 1}, second)
            self.assertEqual({"inserted": 1, "duplicates": 0}, third)

            conn = sqlite3.connect(db_path)
            try:
                rows = conn.execute(
                    "SELECT billed_amount FROM ingested_claims ORDER BY billed_amount"
                ).fetchall()
            finally:
                conn.close()
            # Amounts are stored as exact decimal text, never floats.
            self.assertEqual([("1200.00",), ("99.99",)], rows)

    def test_corrupt_database_header_fails_loudly(self):
        with tempfile.TemporaryDirectory() as tmp:
            corrupt = Path(tmp) / "corrupt.db"
            corrupt.write_bytes(b"this is not a sqlite database header" * 8)
            with self.assertRaises(sqlite3.DatabaseError):
                IdempotentClaimLedger(str(corrupt))


class ExactDecimalLedgerTests(unittest.TestCase):
    def _record(self, claim_id, fmv):
        return {
            "recorded_at": "2026-12-21T00:00:00Z",
            "claim_id": claim_id,
            "status": "ok",
            "fmv_amount": fmv,
            "variance_ratio": "0.1",
            "variance_pct": "10.0",
            "violation_count": 0,
            "violations": [],
        }

    def test_jsonl_roundtrip_sums_without_float_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "ledger.jsonl"
            write_jsonl_ledger(
                ledger_path,
                [self._record("CLM-1", "1200.10"), self._record("CLM-2", "0.20")],
            )
            entries = read_ledger_entries(ledger_path)
            total = sum((entry.fmv_amount for entry in entries), Decimal("0"))
            self.assertEqual(Decimal("1200.30"), total)
            # Decimal equality ignores scale; the point is exactness, shown by
            # the classic binary-float drift on the same values.
            self.assertEqual(Decimal("0.3"), Decimal("0.1") + Decimal("0.2"))
            self.assertNotEqual(Decimal("0.3"), Decimal(str(0.1 + 0.2)))

    def test_malformed_line_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "ledger.jsonl"
            ledger_path.write_text('{"claim_id": "CLM-1"}\n', encoding="utf-8")
            with self.assertRaises(LedgerValidationError):
                read_ledger_entries(ledger_path)


if __name__ == "__main__":
    unittest.main()
