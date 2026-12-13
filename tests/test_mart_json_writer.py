"""Tests for the atomic mart JSON writer."""

from __future__ import annotations

import datetime as dt
import json
import os
import stat
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from src.audit_engine import AuditResult, AuditViolation, ClaimStatus
from src.ledger_aggregator import LedgerMartSummary, StatusSummary
from src.ledger_reader import LedgerEntry, stream_ledger_file
from src.mart_json_writer import (
    aggregate_entries_and_write_mart_json,
    aggregate_file_and_write_mart_json,
    write_ledger_mart_json,
)
from src.pii_ledger import PIIScrubber, write_audit_ledger_jsonl

VALID_TEST_SALT = b"0123456789abcdef0123456789abcdef"


def _sample_summary() -> LedgerMartSummary:
    pass_status = StatusSummary(
        status="PASS",
        entry_count=1,
        violation_count=0,
        total_fmv_amount=Decimal("101.20"),
        total_variance_ratio=Decimal("1.0000"),
        total_variance_pct=Decimal("0.00"),
        mean_fmv_amount=Decimal("101.20"),
        mean_variance_ratio=Decimal("1.0000"),
        mean_variance_pct=Decimal("0.00"),
    )
    flagged_status = StatusSummary(
        status="FLAGGED",
        entry_count=1,
        violation_count=1,
        total_fmv_amount=Decimal("202.40"),
        total_variance_ratio=Decimal("2.0000"),
        total_variance_pct=Decimal("100.00"),
        mean_fmv_amount=Decimal("202.40"),
        mean_variance_ratio=Decimal("2.0000"),
        mean_variance_pct=Decimal("100.00"),
    )
    return LedgerMartSummary(
        total_entries=2,
        total_violations=1,
        total_fmv_amount=Decimal("303.60"),
        total_variance_ratio=Decimal("3.0000"),
        total_variance_pct=Decimal("100.00"),
        mean_fmv_amount=Decimal("151.80"),
        mean_variance_ratio=Decimal("1.5000"),
        mean_variance_pct=Decimal("50.00"),
        by_status={"FLAGGED": flagged_status, "PASS": pass_status},
        violations_by_rule={"PA_SOL_4YR": 1},
    )


class TestMartJsonWriter(unittest.TestCase):
    def test_writes_atomic_json_with_0700_dir_and_0600_file_permissions(self) -> None:
        summary = _sample_summary()

        with tempfile.TemporaryDirectory() as tmp:
            mart_dir = Path(tmp) / "public_mart"
            out_file = mart_dir / "mart_summary.json"

            # Seed stale content to confirm atomic replacement
            mart_dir.mkdir(parents=True, exist_ok=True)
            out_file.write_text('{"stale": "old-snapshot"}\n', encoding="utf-8")

            returned = write_ledger_mart_json(out_file, summary)
            self.assertEqual(returned, out_file)
            self.assertTrue(out_file.exists())

            # No temporary staging artifacts left behind
            dir_entries = sorted(p.name for p in mart_dir.iterdir())
            self.assertEqual(dir_entries, ["mart_summary.json"])

            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(mart_dir.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(out_file.stat().st_mode), 0o600)

            raw_text = out_file.read_text(encoding="utf-8")
            self.assertNotIn("stale", raw_text)
            self.assertTrue(raw_text.endswith("\n"))

            decoded = json.loads(raw_text)
            self.assertEqual(decoded["total_entries"], 2)
            self.assertEqual(decoded["total_violations"], 1)
            self.assertEqual(
                Decimal(decoded["total_fmv_amount"]), Decimal("303.60")
            )
            self.assertEqual(
                Decimal(decoded["total_variance_ratio"]), Decimal("3.0000")
            )
            self.assertEqual(
                Decimal(decoded["total_variance_pct"]), Decimal("100.00")
            )
            self.assertEqual(
                Decimal(decoded["mean_fmv_amount"]), Decimal("151.80")
            )
            self.assertEqual(
                Decimal(decoded["mean_variance_ratio"]), Decimal("1.5000")
            )
            self.assertEqual(
                Decimal(decoded["mean_variance_pct"]), Decimal("50.00")
            )
            self.assertEqual(decoded["by_status"]["PASS"]["entry_count"], 1)
            self.assertEqual(
                Decimal(decoded["by_status"]["FLAGGED"]["total_fmv_amount"]),
                Decimal("202.40"),
            )
            self.assertEqual(decoded["violations_by_rule"], {"PA_SOL_4YR": 1})

    def test_cleans_up_temp_file_on_write_error_and_preserves_existing_file(
        self,
    ) -> None:
        summary = _sample_summary()

        with tempfile.TemporaryDirectory() as tmp:
            mart_dir = Path(tmp) / "mart_err"
            mart_dir.mkdir(parents=True, exist_ok=True)
            out_file = mart_dir / "mart_summary.json"
            original_payload = '{"preserved": true}\n'
            out_file.write_text(original_payload, encoding="utf-8")

            with patch(
                "src.mart_json_writer.os.write", side_effect=OSError("disk write error")
            ):
                with self.assertRaises(OSError):
                    write_ledger_mart_json(out_file, summary)

            # Original file remains intact and no .tmp files remain
            self.assertEqual(
                out_file.read_text(encoding="utf-8"), original_payload
            )
            self.assertEqual(
                [p.name for p in mart_dir.iterdir()], ["mart_summary.json"]
            )

    def test_rejects_invalid_summary_type_or_directory_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target_dir = Path(tmp) / "a_directory"
            target_dir.mkdir()

            with self.assertRaises(TypeError):
                write_ledger_mart_json(
                    Path(tmp) / "out.json", {"bad": "type"}  # type: ignore[arg-type]
                )

            with self.assertRaises(ValueError):
                write_ledger_mart_json(target_dir, _sample_summary())

    def test_end_to_end_jsonl_ledger_to_atomic_mart_json(self) -> None:
        scrubber = PIIScrubber(VALID_TEST_SALT)
        fixed_ts = dt.datetime(2026, 12, 13, 11, 33, 0, tzinfo=dt.timezone.utc)
        audit_results = [
            AuditResult(
                claim_id="CLM-M1",
                status=ClaimStatus.PASS,
                fmv_amount=Decimal("101.20"),
                variance_ratio=Decimal("1.0000"),
                variance_pct=Decimal("0.00"),
                violations=[],
            ),
            AuditResult(
                claim_id="CLM-M2",
                status=ClaimStatus.FLAGGED,
                fmv_amount=Decimal("202.40"),
                variance_ratio=Decimal("2.0000"),
                variance_pct=Decimal("100.00"),
                violations=[
                    AuditViolation(
                        rule_id="NSA_SURPRISE_BILL",
                        citation="42 U.S.C. § 300gg-111 / 45 CFR § 149",
                        severity="CRITICAL",
                        message="Out-of-network emergency charge exceeds FMV.",
                    )
                ],
            ),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jsonl_path = root / "curated_ledger" / "audit.jsonl"
            json_out = root / "marts" / "summary.json"

            write_audit_ledger_jsonl(
                jsonl_path,
                audit_results,
                scrubber=scrubber,
                recorded_at=fixed_ts,
            )

            summary, written = aggregate_file_and_write_mart_json(
                jsonl_path, json_out
            )
            self.assertEqual(written, json_out)
            self.assertTrue(json_out.exists())

            entries: list[LedgerEntry] = list(stream_ledger_file(jsonl_path))
            alt_summary, _ = aggregate_entries_and_write_mart_json(
                root / "marts" / "summary_alt.json",
                entries,
            )
            self.assertEqual(summary, alt_summary)

            parsed = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(
                Decimal(parsed["total_fmv_amount"]), Decimal("303.60")
            )
            self.assertEqual(
                parsed["violations_by_rule"], {"NSA_SURPRISE_BILL": 1}
            )


if __name__ == "__main__":
    unittest.main()
