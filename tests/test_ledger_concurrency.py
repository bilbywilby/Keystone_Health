"""Concurrency and idempotency tests for the SQLite claim ledger."""

from __future__ import annotations

import concurrent.futures
import sqlite3
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from src.ingestion_guards import ClaimRecord, IdempotentClaimLedger


class TestSQLiteLedgerConcurrency(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "ledger.sqlite3"
        # Initialize schema + WAL once so worker threads never race on DDL.
        IdempotentClaimLedger(str(self.db_path)).close()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _record(
        self, worker_id: int, seq: int, *, shared: bool = False
    ) -> ClaimRecord:
        if shared:
            return ClaimRecord(
                claim_id=f"CLM-SHARED-{worker_id}",
                policy_id="POL-SHARED",
                service_date="2026-05-01",
                provider_npi="1234567890",
                billed_amount=Decimal("100.00"),
                allowed_amount=Decimal("80.00"),
                paid_amount=Decimal("70.00"),
            )
        return ClaimRecord(
            claim_id=f"CLM-{worker_id}-{seq}",
            policy_id=f"POL-{worker_id}",
            service_date=f"2026-05-{(seq % 28) + 1:02d}",
            provider_npi="1234567890",
            billed_amount=Decimal(100 + worker_id * 1000 + seq),
            allowed_amount=Decimal("80.00"),
            paid_amount=Decimal("70.00"),
        )

    def _worker(
        self, worker_id: int, *, shared: bool = False, items: int = 25
    ) -> dict[str, int]:
        records = [
            self._record(worker_id, seq, shared=shared) for seq in range(items)
        ]
        with IdempotentClaimLedger(str(self.db_path)) as ledger:
            return ledger.ingest_batch(records)

    def test_concurrent_unique_writes_succeed_without_lock_errors(self) -> None:
        workers, items = 8, 25
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            outcomes = list(pool.map(lambda w: self._worker(w, items=items), range(workers)))

        self.assertEqual(sum(o["inserted"] for o in outcomes), workers * items)
        self.assertEqual(sum(o["duplicates"] for o in outcomes), 0)

        with sqlite3.connect(self.db_path) as conn:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()
            self.assertEqual(integrity[0], "ok")
            stored = conn.execute("SELECT COUNT(*) FROM ingested_claims").fetchone()[0]
        self.assertEqual(stored, workers * items)

    def test_concurrent_duplicate_composite_keys_are_idempotent(self) -> None:
        workers, items = 8, 25
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            outcomes = list(
                pool.map(lambda w: self._worker(w, shared=True, items=items), range(workers))
            )

        self.assertEqual(sum(o["inserted"] for o in outcomes), 1)
        self.assertEqual(
            sum(o["duplicates"] for o in outcomes), workers * items - 1
        )
        with sqlite3.connect(self.db_path) as conn:
            stored = conn.execute("SELECT COUNT(*) FROM ingested_claims").fetchone()[0]
        self.assertEqual(stored, 1)


if __name__ == "__main__":
    unittest.main()
