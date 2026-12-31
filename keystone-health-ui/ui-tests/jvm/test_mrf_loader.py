#!/usr/bin/env python3
"""Zero-dependency unittest suite for mrf_loader.py."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Ensure mrf_loader is importable from the project's Python package.
# The mrf_loader module lives at the repo root (keystone-health/),
# so we add the repo root to sys.path here; the test is invoked from
# ui-tests/jvm/, two levels down, so we go up two directories.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import mrf_loader


MINIMAL_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS hospitals (
    hospital_id             TEXT PRIMARY KEY,
    npi_type2               TEXT NOT NULL UNIQUE,
    ccn                     TEXT,
    hospital_name           TEXT NOT NULL,
    county_fips             TEXT NOT NULL,
    rating_area             TEXT,
    phc4_region             TEXT,
    ownership_type          TEXT NOT NULL DEFAULT 'unknown',
    created_at_utc          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mrf_snapshots (
    snapshot_id             TEXT PRIMARY KEY,
    hospital_id             TEXT NOT NULL REFERENCES hospitals(hospital_id) ON DELETE CASCADE,
    source_url              TEXT NOT NULL,
    file_format             TEXT NOT NULL CHECK (file_format IN ('json', 'csv')),
    published_date          TEXT NOT NULL,
    lookback_start_date     TEXT NOT NULL,
    lookback_end_date       TEXT NOT NULL,
    attestation_official    TEXT NOT NULL,
    attestation_attested    INTEGER NOT NULL CHECK (attestation_attested IN (0, 1)),
    sha256_hex              TEXT NOT NULL,
    byte_size               INTEGER NOT NULL CHECK (byte_size >= 0),
    ingested_at_utc         TEXT NOT NULL,
    verified_status         TEXT NOT NULL DEFAULT 'unverified'
        CHECK (verified_status IN ('verified', 'unverified', 'stale', 'rejected'))
);

CREATE TABLE IF NOT EXISTS mrf_items (
    item_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_id             TEXT NOT NULL REFERENCES mrf_snapshots(snapshot_id) ON DELETE CASCADE,
    code_type               TEXT NOT NULL,
    code_value              TEXT NOT NULL,
    code_modifier           TEXT NOT NULL DEFAULT '',
    description             TEXT NOT NULL,
    setting                 TEXT NOT NULL DEFAULT 'both',
    gross_charge_cents      INTEGER,
    cash_price_cents        INTEGER,
    min_negotiated_cents    INTEGER,
    max_negotiated_cents    INTEGER,
    allowed_p10_cents       INTEGER,
    allowed_median_cents    INTEGER,
    allowed_p90_cents       INTEGER,
    allowed_count           INTEGER,
    allowed_count_masked    INTEGER NOT NULL DEFAULT 0,
    UNIQUE (snapshot_id, code_type, code_value, code_modifier, setting)
);

CREATE TABLE IF NOT EXISTS mrf_payer_rates (
    payer_rate_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id                 INTEGER NOT NULL REFERENCES mrf_items(item_id) ON DELETE CASCADE,
    payer_name              TEXT NOT NULL,
    plan_name               TEXT NOT NULL DEFAULT '',
    methodology             TEXT NOT NULL CHECK (methodology IN ('dollar', 'percent', 'algorithm', 'other')),
    negotiated_cents        INTEGER,
    algorithm_text          TEXT,
    allowed_p10_cents       INTEGER,
    allowed_median_cents    INTEGER,
    allowed_p90_cents       INTEGER,
    allowed_count           INTEGER
);
"""


def _sample_mrf_payload(entries: list[dict]) -> dict:
    return {
        "hospital_name": "Lehigh Valley Test Hospital",
        "npi": ["1234567890"],
        "last_updated_on": "2026-06-01",
        "lookback_period": {"start": "2025-03-01", "end": "2026-05-31"},
        "attestation": {"official": "Pat Morgan, CFO", "attested": True},
        "standard_charge_information": entries,
    }


class TestMrfLoader(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="mrf_loader_test_"))
        self.schema_path = self.tmp_dir / "schema.sql"
        self.schema_path.write_text(MINIMAL_SCHEMA_SQL, encoding="utf-8")
        self.db_path = self.tmp_dir / "benchmarks.sqlite"

    def tearDown(self) -> None:
        for p in sorted(self.tmp_dir.rglob("*"), reverse=True):
            if p.is_file() or p.is_symlink():
                p.unlink()
            elif p.is_dir():
                p.rmdir()
        if self.tmp_dir.exists():
            self.tmp_dir.rmdir()


class TestMrfLoader:

    def test_chunk_boundary_json_decoding_with_escapes_and_split_key(self) -> None:
        payload = _sample_mrf_payload([
            {
                "description": 'ED visit "level 4" {braces} and \\backslash\\ across chunk',
                "code_information": [{"type": "CPT", "code": "99284"}],
                "standard_charge_information": [
                    {
                        "setting": "outpatient",
                        "basic_charge_information": {
                            "gross_charge": "2450.00",
                            "discounted_cash": "980.00",
                            "minimum": "610.00",
                            "maximum": "1540.00",
                        },
                        "tenth_percentile_allowed_amount": "520.00",
                        "median_allowed_amount": "845.00",
                        "ninetieth_percentile_allowed_amount": "1390.00",
                        "count_of_allowed_amounts": 412,
                        "payers_information": [],
                    }
                ],
                },
                {
                    "description": "CT head without contrast",
                    "code_information": [{"type": "HCPCS", "code": "70450"}],
                    "standard_charge_information": [
                        {
                            "setting": "outpatient",
                            "basic_charge_information": {"discounted_cash": "310.50"},
                            "count_of_allowed_amounts": 88,
                            "payers_information": [],
                        }
                    ],
                },
            ])
        raw_text = json.dumps(payload, separators=(",", ":"))
        # Force the "standard_charge_information" key and objects to split across tiny chunks.
        key_pos = raw_text.find('"standard_charge_information"')
        split_point = key_pos + 10
        chunks = [
            raw_text[:split_point],
            raw_text[split_point : split_point + 73],
            raw_text[split_point + 73 : split_point + 190],
            raw_text[split_point + 190 :],
        ]
        mrf_path = self.tmp_dir / "split_mrf.json"
        with mrf_path.open("w", encoding="utf-8") as handle:
            for chunk in chunks:
                handle.write(chunk)

        decoded = list(mrf_loader.iter_json_array_objects(mrf_path, chunk_size=19))
        self.assertEqual(len(decoded), 2)
        self.assertEqual(decoded[0]["code_information"][0]["code"], "99284")
        self.assertIn("{braces}", decoded[0]["description"])
        self.assertEqual(decoded[1]["code_information"][0]["code"], "70450")

        summary = mrf_loader.ingest_mrf_json(
            mrf_path=mrf_path,
            db_path=self.db_path,
            schema_path=self.schema_path,
            county_fips="42077",
            batch_size=1,
        )
        self.assertEqual(summary["entries_seen"], 2)
        self.assertEqual(summary["items_upserted"], 2)

        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT cash_price_cents, allowed_p10_cents, allowed_median_cents,
                       allowed_p90_cents, allowed_count, allowed_count_masked
                FROM mrf_items WHERE code_value = '99284'
                """
            ).fetchone()
        self.assertEqual(row, (98000, 52000, 84500, 139000, 412, 0))

    def test_iter_json_array_objects_raises_on_truncated_stream(self) -> None:
        mrf_path = self.tmp_dir / "truncated.json"
        mrf_path.write_text(
            '{"hospital_name":"Truncated","standard_charge_information":[{"description":"x"',
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            list(mrf_loader.iter_json_array_objects(mrf_path, chunk_size=16))

    def test_masked_allowed_amount_counts_and_upsert_retention(self) -> None:
        mrf_path = self.tmp_dir / "masked_mrf.json"
        payload = _sample_mrf_payload([
            {
                "description": "Suppressed small-cell count",
                "code_information": [{"type": "CPT", "code": "99213"}],
                "standard_charge_information": [
                    {
                        "setting": "outpatient",
                        "basic_charge_information": {"discounted_cash": "120.00"},
                        "median_allowed_amount": "105.00",
                        "count_of_allowed_amounts": "1-10",
                        "payers_information": [],
                    }
                ],
            }
        ])
        mrf_path.write_text(json.dumps(payload), encoding="utf-8")

        mrf_loader.ingest_mrf_json(
            mrf_path=mrf_path,
            db_path=self.db_path,
            schema_path=self.schema_path,
            county_fips="42101",
            batch_size=10,
        )

        with sqlite3.connect(self.db_path) as conn:
            count, masked = conn.execute(
                "SELECT allowed_count, allowed_count_masked FROM mrf_items WHERE code_value = '99213'"
            ).fetchone()
        self.assertIsNone(count)
        self.assertEqual(masked, 1)

        # Re-ingesting with an unmasked integer count preserves allowed_count_masked=1 via MAX().
        payload["standard_charge_information"][0][
            "standard_charge_information"
        ][0]["count_of_allowed_amounts"] = 25
        mrf_path.write_text(json.dumps(payload), encoding="utf-8")
        mrf_loader.ingest_mrf_json(
            mrf_path=mrf_path,
            db_path=self.db_path,
            schema_path=self.schema_path,
            county_fips="42101",
            batch_size=10,
        )
        with sqlite3.connect(self.db_path) as conn:
            count_after, masked_after = conn.execute(
                "SELECT allowed_count, allowed_count_masked FROM mrf_items WHERE code_value = '99213'"
            ).fetchone()
        self.assertEqual(count_after, 25)
        self.assertEqual(masked_after, 1)

    def test_transaction_rollback_preserves_prior_batch_and_excludes_failed_batch(self) -> None:
        mrf_path = self.tmp_dir / "rollback_mrf.json"
        payload = _sample_mrf_payload([
            {
                "description": "Batch 1 item",
                "code_information": [{"type": "CPT", "code": "99281"}],
                "standard_charge_information": [{"setting": "outpatient", "payers_information": []}],
            },
            {
                "description": "Batch 2 item (triggers failure)",
                "code_information": [{"type": "CPT", "code": "99282"}],
                "standard_charge_information": [{"setting": "outpatient", "payers_information": []}],
            },
        ])
        mrf_path.write_text(json.dumps(payload), encoding="utf-8")

        real_extract = mrf_loader._extract_item_rows
        call_counter = {"n": 0}

        def failing_extract(snapshot_id: str, entry: dict):
            call_counter["n"] += 1
            if call_counter["n"] == 2:
                raise RuntimeError("simulated mid-ingestion parse failure")
            return real_extract(snapshot_id, entry)

        with mock.patch.object(mrf_loader, "_extract_item_rows", side_effect=failing_extract):
            with self.assertRaises(RuntimeError):
                mrf_loader.ingest_mrf_json(
                    mrf_path=mrf_path,
                    db_path=self.db_path,
                    schema_path=self.schema_path,
                    county_fips="42077",
                    batch_size=1,
                )

        with sqlite3.connect(self.db_path) as conn:
            codes = [
                r[0]
                for r in conn.execute("SELECT code_value FROM mrf_items ORDER BY code_value").fetchall()
            ]
            in_tx = conn.execute("PRAGMA read_uncommitted").fetchone()
        self.assertEqual(codes, ["99281"])
        self.assertIsNotNone(in_tx)


# Additional MRF rollback / cascade / FK-check tests (shared in integration pass)

    def test_payer_rate_insert_failure_rolls_back_parent_mrf_item_in_same_batch(self) -> None:
        mrf_path = self.tmp_dir / "payer_rollback_mrf.json"
        payload = _sample_mrf_payload([
            {
                "description": "Prior committed batch item",
                "code_information": [{"type": "CPT", "code": "99281"}],
                "standard_charge_information": [
                    {
                        "setting": "outpatient",
                        "basic_charge_information": {"discounted_cash": "200.00"},
                        "payers_information": [],
                    }
                ],
            },
            {
                "description": "Item whose payer rate insert fails",
                "code_information": [{"type": "CPT", "code": "99283"}],
                "standard_charge_information": [
                    {
                        "setting": "outpatient",
                        "basic_charge_information": {"discounted_cash": "500.00"},
                        "payers_information": [
                            {
                                "payer_name": "Test Commercial Plan",
                                "plan_name": "PPO",
                                "methodology": "dollar",
                                "standard_charge_dollar": "450.00",
                            }
                        ],
                    }
                ],
            },
        ])
        mrf_path.write_text(json.dumps(payload), encoding="utf-8")

        real_connect = mrf_loader.sqlite3.connect
        wrapped_connections: list[sqlite3.Connection] = []

        class FailingPayerInsertCursor:
            def __init__(self, inner: sqlite3.Cursor) -> None:
                self._inner = inner

            def execute(self, sql: str, params=()):
                if "INSERT INTO mrf_payer_rates" in sql:
                    raise sqlite3.IntegrityError("simulated mrf_payer_rates insert failure")
                return self._inner.execute(sql, params)

            def executemany(self, sql: str, seq_of_params):
                if "INSERT INTO mrf_payer_rates" in sql:
                    raise sqlite3.IntegrityError("simulated mrf_payer_rates executemany failure")
                return self._inner.executemany(sql, seq_of_params)

            def __getattr__(self, name: str):
                return getattr(self._inner, name)

        class FailingPayerInsertConnection:
            def __init__(self, inner: sqlite3.Connection) -> None:
                self._inner = inner

            def execute(self, sql: str, params=()):
                if "INSERT INTO mrf_payer_rates" in sql:
                    raise sqlite3.IntegrityError("simulated mrf_payer_rates insert failure")
                return self._inner.execute(sql, params)

            def executemany(self, sql: str, seq_of_params):
                if "INSERT INTO mrf_payer_rates" in sql:
                    raise sqlite3.IntegrityError("simulated mrf_payer_rates executemany failure")
                return self._inner.executemany(sql, seq_of_params)

            def cursor(self):
                return FailingPayerInsertCursor(self._inner.cursor())

            def __getattr__(self, name: str):
                return getattr(self._inner, name)

        def guarded_connect(*args, **kwargs):
            conn = real_connect(*args, **kwargs)
            wrapped = FailingPayerInsertConnection(conn)
            wrapped_connections.append(wrapped)
            return wrapped

        with mock.patch.object(mrf_loader.sqlite3, "connect", side_effect=guarded_connect):
            with self.assertRaises(sqlite3.IntegrityError):
                mrf_loader.ingest_mrf_json(
                    mrf_path=mrf_path,
                    db_path=self.db_path,
                    schema_path=self.schema_path,
                    county_fips="42077",
                    batch_size=1,
                )

        with real_connect(self.db_path) as conn:
            item_codes = [
                r[0]
                for r in conn.execute("SELECT code_value FROM mrf_items ORDER BY code_value").fetchall()
            ]
            payer_count = conn.execute("SELECT COUNT(*) FROM mrf_payer_rates").fetchone()[0]

        self.assertEqual(item_codes, ["99281"])
        self.assertEqual(payer_count, 0)

    def test_delete_mrf_snapshot_cascades_to_items_and_payer_rates(self) -> None:
        mrf_path = self.tmp_dir / "cascade_mrf.json"
        payload = _sample_mrf_payload([
            {
                "description": "ED visit level 4",
                "code_information": [{"type": "CPT", "code": "99284"}],
                "standard_charge_information": [
                    {
                        "setting": "outpatient",
                        "basic_charge_information": {
                            "gross_charge": "2450.00",
                            "discounted_cash": "980.00",
                        },
                        "payers_information": [
                            {
                                "payer_name": "Commercial PPO",
                                "plan_name": "Gold",
                                "methodology": "dollar",
                                "standard_charge_dollar": "1120.00",
                            }
                        ],
                    }
                ],
            }
        ])
        mrf_path.write_text(json.dumps(payload), encoding="utf-8")

        summary = mrf_loader.ingest_mrf_json(
            mrf_path=mrf_path,
            db_path=self.db_path,
            schema_path=self.schema_path,
            county_fips="42077",
            batch_size=10,
        )
        snapshot_id = summary["snapshot_id"]

        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("PRAGMA foreign_keys = ON")

            items_before = conn.execute(
                "SELECT COUNT(*) FROM mrf_items WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()[0]
            payers_before = conn.execute(
                """
                SELECT COUNT(*) FROM mrf_payer_rates pr
                JOIN mrf_items i ON i.item_id = pr.item_id
                WHERE i.snapshot_id = ?
                """,
                (snapshot_id,),
            ).fetchone()[0]
            self.assertEqual(items_before, 1)
            self.assertEqual(payers_before, 1)

            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM mrf_snapshots WHERE snapshot_id = ?", (snapshot_id,))
            conn.execute("COMMIT")

            snapshots_after = conn.execute(
                "SELECT COUNT(*) FROM mrf_snapshots WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()[0]
            items_after = conn.execute(
                "SELECT COUNT(*) FROM mrf_items WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()[0]
            payers_after = conn.execute("SELECT COUNT(*) FROM mrf_payer_rates").fetchone()[0]

            self.assertEqual(snapshots_after, 0)
            self.assertEqual(items_after, 0)
            self.assertEqual(payers_after, 0)
        finally:
            conn.close()

    def test_delete_mrf_snapshot_leaves_orphaned_items_when_foreign_keys_off(self) -> None:
        mrf_path = self.tmp_dir / "orphan_mrf.json"
        payload = _sample_mrf_payload([
            {
                "description": "ED visit level 4",
                "code_information": [{"type": "CPT", "code": "99284"}],
                "standard_charge_information": [
                    {
                        "setting": "outpatient",
                        "basic_charge_information": {
                            "gross_charge": "2450.00",
                            "discounted_cash": "980.00",
                        },
                        "payers_information": [],
                    }
                ],
            }
        ])
        mrf_path.write_text(json.dumps(payload), encoding="utf-8")

        summary = mrf_loader.ingest_mrf_json(
            mrf_path=mrf_path,
            db_path=self.db_path,
            schema_path=self.schema_path,
            county_fips="42077",
            batch_size=10,
        )
        snapshot_id = summary["snapshot_id"]

        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("PRAGMA foreign_keys = OFF")
            fk_state = conn.execute("PRAGMA foreign_keys").fetchone()[0]
            self.assertEqual(fk_state, 0)

            items_before = conn.execute(
                "SELECT COUNT(*) FROM mrf_items WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()[0]
            payers_before = conn.execute(
                """
                SELECT COUNT(*) FROM mrf_payer_rates pr
                JOIN mrf_items i ON i.item_id = pr.item_id
                WHERE i.snapshot_id = ?
                """,
                (snapshot_id,),
            ).fetchone()[0]
            self.assertEqual(items_before, 1)
            self.assertEqual(payers_before, 1)

            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM mrf_snapshots WHERE snapshot_id = ?", (snapshot_id,))
            conn.execute("COMMIT")

            snapshots_after = conn.execute(
                "SELECT COUNT(*) FROM mrf_snapshots WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()[0]
            orphaned_items = conn.execute(
                "SELECT COUNT(*) FROM mrf_items WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()[0]
            payers_after = conn.execute("SELECT COUNT(*) FROM mrf_payer_rates").fetchone()[0]

            self.assertEqual(snapshots_after, 0)
            self.assertEqual(orphaned_items, 1)
            self.assertEqual(payers_after, 1)
        finally:
            conn.close()

    def test_foreign_key_check_reports_orphaned_items_after_snapshot_delete(self) -> None:
        mrf_path = self.tmp_dir / "fk_check_mrf.json"
        payload = _sample_mrf_payload([
            {
                "description": "ED visit level 4",
                "code_information": [{"type": "CPT", "code": "99284"}],
                "standard_charge_information": [
                    {
                        "setting": "outpatient",
                        "basic_charge_information": {
                            "gross_charge": "2450.00",
                            "discounted_cash": "980.00",
                        },
                        "payers_information": [],
                    }
                ],
            }
        ])
        mrf_path.write_text(json.dumps(payload), encoding="utf-8")

        summary = mrf_loader.ingest_mrf_json(
            mrf_path=mrf_path,
            db_path=self.db_path,
            schema_path=self.schema_path,
            county_fips="42077",
            batch_size=10,
        )
        snapshot_id = summary["snapshot_id"]

        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("PRAGMA foreign_keys = OFF")
            orphan_item_id = conn.execute(
                "SELECT item_id FROM mrf_items WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()[0]

            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM mrf_snapshots WHERE snapshot_id = ?", (snapshot_id,))
            conn.execute("COMMIT")

            violations = conn.execute("PRAGMA foreign_key_check").fetchall()
            self.assertEqual(len(violations), 1)
            table, rowid, parent, fkid = violations[0]
            self.assertEqual(table, "mrf_items")
            self.assertEqual(rowid, orphan_item_id)
            self.assertEqual(parent, "mrf_snapshots")
            self.assertIsInstance(fkid, int)
        finally:
            conn.close()