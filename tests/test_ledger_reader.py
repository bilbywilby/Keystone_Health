"""Tests for the streaming JSONL ledger reader."""

from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from src.audit_engine import AuditResult, AuditViolation, ClaimStatus
from src.ledger_reader import (
    DECIMAL_LEDGER_FIELDS,
    REQUIRED_LEDGER_COLUMNS,
    LedgerEntry,
    LedgerValidationError,
    parse_ledger_line,
    read_ledger_entries,
    stream_ledger_file,
    stream_ledger_lines,
    validate_ledger_columns_only,
)
from src.pii_ledger import PIIScrubber, write_audit_ledger_jsonl

VALID_TEST_SALT = b"0123456789abcdef0123456789abcdef"


def _valid_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "recorded_at": "2026-12-13T11:33:00+00:00",
        "claim_id": "CLM-2026-0042",
        "status": "FLAGGED",
        "fmv_amount": "101.20",
        "variance_ratio": "1.1364",
        "variance_pct": "13.64",
        "violation_count": 1,
        "violations": [
            {
                "rule_id": "PA_SOL_4YR",
                "citation": "42 Pa.C.S. § 5525(a)",
                "severity": "HIGH",
                "message": "Service date exceeds 4-year statute of limitations.",
            }
        ],
        "metadata": {"rating_area": "RA3"},
    }
    payload.update(overrides)
    return payload


class TestParseLedgerLineAndExactDecimals(unittest.TestCase):
    def test_parse_ledger_line_parses_valid_entry_and_exact_decimals(self) -> None:
        raw_line = json.dumps(_valid_payload())
        entry = parse_ledger_line(raw_line, line_number=7)

        self.assertIsInstance(entry, LedgerEntry)
        self.assertEqual(entry.line_number, 7)
        self.assertEqual(entry.claim_id, "CLM-2026-0042")
        self.assertEqual(entry.status, "FLAGGED")
        self.assertEqual(entry.recorded_at, "2026-12-13T11:33:00+00:00")
        self.assertEqual(entry.violation_count, 1)
        self.assertEqual(len(entry.violations), 1)
        self.assertEqual(entry.violations[0]["rule_id"], "PA_SOL_4YR")
        self.assertEqual(entry.metadata, {"rating_area": "RA3"})

        self.assertIsInstance(entry.fmv_amount, Decimal)
        self.assertIsInstance(entry.variance_ratio, Decimal)
        self.assertIsInstance(entry.variance_pct, Decimal)
        self.assertEqual(entry.fmv_amount, Decimal("101.20"))
        self.assertEqual(entry.variance_ratio, Decimal("1.1364"))
        self.assertEqual(entry.variance_pct, Decimal("13.64"))

    def test_exact_decimal_parsing_preserves_high_precision_without_float_drift(
        self,
    ) -> None:
        raw_line = json.dumps(
            _valid_payload(
                fmv_amount="0.10",
                variance_ratio="0.3000000000000000444089209850062616169452667236328125",
                variance_pct="200.0000",
            )
        )
        entry = parse_ledger_line(raw_line, line_number=1)
        self.assertEqual(entry.fmv_amount, Decimal("0.10"))
        self.assertEqual(
            entry.variance_ratio,
            Decimal("0.3000000000000000444089209850062616169452667236328125"),
        )
        self.assertEqual(entry.variance_pct, Decimal("200.0000"))

    def test_rejects_non_finite_boolean_and_invalid_decimal_values(self) -> None:
        bad_values = [
            "NaN",
            "Infinity",
            "-Infinity",
            True,
            False,
            "",
            "   ",
            "abc-123",
            None,
        ]
        for field_name in DECIMAL_LEDGER_FIELDS:
            for bad_val in bad_values:
                with self.subTest(field_name=field_name, bad_val=bad_val):
                    line = json.dumps(_valid_payload(**{field_name: bad_val}))
                    with self.assertRaises(LedgerValidationError) as ctx:
                        parse_ledger_line(line, line_number=12)
                    self.assertIn("Line 12:", str(ctx.exception))
                    self.assertIn(field_name, str(ctx.exception))


class TestMissingColumnsAndSchemaValidation(unittest.TestCase):
    def test_missing_each_required_column_raises_ledger_validation_error(self) -> None:
        base = _valid_payload()
        for col in sorted(REQUIRED_LEDGER_COLUMNS):
            with self.subTest(missing_column=col):
                incomplete = dict(base)
                incomplete.pop(col)
                line = json.dumps(incomplete)

                with self.assertRaises(LedgerValidationError) as ctx:
                    parse_ledger_line(line, line_number=4)

                msg = str(ctx.exception)
                self.assertIn("Line 4:", msg)
                self.assertIn("missing required ledger columns", msg)
                self.assertIn(col, msg)

    def test_rejects_empty_line_invalid_json_and_bad_violation_count(self) -> None:
        with self.assertRaises(LedgerValidationError) as ctx_empty:
            parse_ledger_line("   \n", line_number=2)
        self.assertIn("Line 2:", str(ctx_empty.exception))

        with self.assertRaises(LedgerValidationError) as ctx_json:
            parse_ledger_line("{not valid json", line_number=5)
        self.assertIn("Line 5:", str(ctx_json.exception))

        for bad_count in (-1, True, False, "1"):
            with self.subTest(bad_count=bad_count):
                line = json.dumps(_valid_payload(violation_count=bad_count))
                with self.assertRaises(LedgerValidationError) as ctx_cnt:
                    parse_ledger_line(line, line_number=9)
                self.assertIn("Line 9:", str(ctx_cnt.exception))
                self.assertIn("violation_count", str(ctx_cnt.exception))

    def test_rejects_malformed_violation_entries(self) -> None:
        bad_violations = [
            "not-a-list",
            ["not-a-dict"],
            [{"rule_id": "ONLY_ONE_FIELD"}],
            [
                {
                    "rule_id": "R1",
                    "citation": "Cite",
                    "severity": "HIGH",
                    "message": 999,
                }
            ],
        ]
        for bad_v in bad_violations:
            with self.subTest(bad_violations=bad_v):
                line = json.dumps(_valid_payload(violations=bad_v))
                with self.assertRaises(LedgerValidationError) as ctx:
                    parse_ledger_line(line, line_number=6)
                self.assertIn("Line 6:", str(ctx.exception))


class TestStreamLedgerFileAndLineReporting(unittest.TestCase):
    def test_stream_ledger_file_reads_written_jsonl_with_exact_decimals(self) -> None:
        scrubber = PIIScrubber(VALID_TEST_SALT)
        fixed_ts = dt.datetime(2026, 12, 13, 11, 33, 0, tzinfo=dt.timezone.utc)
        results = [
            AuditResult(
                claim_id="CLM-101",
                status=ClaimStatus.PASS,
                fmv_amount=Decimal("101.20"),
                variance_ratio=Decimal("1.0000"),
                variance_pct=Decimal("0.00"),
                violations=[],
            ),
            AuditResult(
                claim_id="CLM-102",
                status=ClaimStatus.CRITICAL_OVERCHARGE,
                fmv_amount=Decimal("253.00"),
                variance_ratio=Decimal("3.0000"),
                variance_pct=Decimal("200.00"),
                violations=[],
            ),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "audit_ledger.jsonl"
            write_audit_ledger_jsonl(
                ledger_path,
                results,
                scrubber=scrubber,
                recorded_at=fixed_ts,
            )

            streamed = list(stream_ledger_file(ledger_path))
            materialized = read_ledger_entries(ledger_path)

        self.assertEqual(len(streamed), 2)
        self.assertEqual(streamed, materialized)
        self.assertEqual(streamed[0].fmv_amount, Decimal("101.20"))
        self.assertEqual(streamed[0].variance_ratio, Decimal("1.0000"))
        self.assertEqual(streamed[1].fmv_amount, Decimal("253.00"))
        self.assertEqual(streamed[1].variance_ratio, Decimal("3.0000"))
        self.assertEqual(streamed[1].variance_pct, Decimal("200.00"))

    def test_stream_ledger_file_reports_exact_line_number_on_invalid_row(self) -> None:
        line1 = json.dumps(_valid_payload(claim_id="CLM-LINE-1")) + "\n"
        line2 = json.dumps(_valid_payload(claim_id="CLM-LINE-2")) + "\n"
        bad_line3 = json.dumps({"claim_id": "CLM-LINE-3-MISSING-COLS"}) + "\n"
        line4 = json.dumps(_valid_payload(claim_id="CLM-LINE-4")) + "\n"

        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "stream_error.jsonl"
            ledger_path.write_text(
                line1 + line2 + bad_line3 + line4, encoding="utf-8"
            )

            gen = stream_ledger_file(ledger_path)
            first = next(gen)
            second = next(gen)
            self.assertEqual(first.claim_id, "CLM-LINE-1")
            self.assertEqual(second.claim_id, "CLM-LINE-2")

            with self.assertRaises(LedgerValidationError) as ctx:
                next(gen)

            err_msg = str(ctx.exception)
            self.assertIn("Line 3:", err_msg)
            self.assertIn("missing required ledger columns", err_msg)

            collected_errors = validate_ledger_columns_only(
                [line1, line2, bad_line3, line4]
            )
            self.assertEqual(len(collected_errors), 1)
            self.assertIn("Line 3:", collected_errors[0])

    def test_stream_ledger_lines_is_lazy_and_stops_only_when_iterated(self) -> None:
        lines = [
            json.dumps(_valid_payload(claim_id="OK-1")),
            "not-json-at-line-2",
        ]
        # Constructing the generator does not raise before iteration
        gen = stream_ledger_lines(lines)
        self.assertEqual(next(gen).claim_id, "OK-1")
        with self.assertRaises(LedgerValidationError) as ctx:
            next(gen)
        self.assertIn("Line 2:", str(ctx.exception))

    def test_stream_ledger_file_missing_path_raises_file_not_found(self) -> None:
        with self.assertRaises(FileNotFoundError):
            list(stream_ledger_file("/nonexistent/path/to/ledger.jsonl"))


if __name__ == "__main__":
    unittest.main()
