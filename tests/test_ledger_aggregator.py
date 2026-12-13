"""Tests for exact-Decimal mart aggregation of ledger entries."""

from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from src.audit_engine import AuditResult, AuditViolation, ClaimStatus
from src.ledger_aggregator import (
    LedgerMartSummary,
    StatusSummary,
    aggregate_ledger_entries,
    aggregate_ledger_file,
)
from src.ledger_reader import LedgerEntry
from src.pii_ledger import PIIScrubber, write_audit_ledger_jsonl

VALID_TEST_SALT = b"0123456789abcdef0123456789abcdef"


def _make_entry(
    *,
    line_number: int = 1,
    claim_id: str = "CLM-001",
    status: str = "PASS",
    fmv_amount: str = "100.00",
    variance_ratio: str = "1.0000",
    variance_pct: str = "0.00",
    violation_count: int = 0,
    violations: list[dict[str, str]] | None = None,
) -> LedgerEntry:
    return LedgerEntry(
        line_number=line_number,
        recorded_at="2026-12-13T11:33:00+00:00",
        claim_id=claim_id,
        status=status,
        fmv_amount=Decimal(fmv_amount),
        variance_ratio=Decimal(variance_ratio),
        variance_pct=Decimal(variance_pct),
        violation_count=violation_count,
        violations=list(violations) if violations is not None else [],
        metadata=None,
    )


class TestLedgerAggregator(unittest.TestCase):
    def test_empty_stream_returns_zero_counts_and_none_means(self) -> None:
        summary = aggregate_ledger_entries([])

        self.assertIsInstance(summary, LedgerMartSummary)
        self.assertEqual(summary.total_entries, 0)
        self.assertEqual(summary.total_violations, 0)
        self.assertEqual(summary.total_fmv_amount, Decimal("0"))
        self.assertEqual(summary.total_variance_ratio, Decimal("0"))
        self.assertEqual(summary.total_variance_pct, Decimal("0"))
        self.assertIsNone(summary.mean_fmv_amount)
        self.assertIsNone(summary.mean_variance_ratio)
        self.assertIsNone(summary.mean_variance_pct)
        self.assertEqual(summary.by_status, {})
        self.assertEqual(summary.violations_by_rule, {})

        as_dict = summary.to_dict()
        self.assertEqual(as_dict["total_fmv_amount"], "0")
        self.assertIsNone(as_dict["mean_fmv_amount"])

    def test_aggregates_status_counts_and_exact_decimal_totals(self) -> None:
        entries = [
            _make_entry(
                line_number=1,
                claim_id="CLM-1",
                status="pass",
                fmv_amount="101.20",
                variance_ratio="0.9000",
                variance_pct="-10.00",
                violation_count=0,
            ),
            _make_entry(
                line_number=2,
                claim_id="CLM-2",
                status="PASS",
                fmv_amount="202.40",
                variance_ratio="1.1000",
                variance_pct="10.00",
                violation_count=0,
            ),
            _make_entry(
                line_number=3,
                claim_id="CLM-3",
                status="FLAGGED",
                fmv_amount="150.00",
                variance_ratio="2.5000",
                variance_pct="150.00",
                violation_count=2,
                violations=[
                    {
                        "rule_id": "NCCI_PTP_UNBUNDLING",
                        "citation": "CMS NCCI Policy Manual",
                        "severity": "HIGH",
                        "message": "Unbundled procedure pair.",
                    },
                    {
                        "rule_id": "PA_SB1071_OUTPATIENT_CAP",
                        "citation": "PA SB 1071",
                        "severity": "MEDIUM",
                        "message": "Outpatient coinsurance exceeds cap.",
                    },
                ],
            ),
        ]

        summary = aggregate_ledger_entries(entries)

        self.assertEqual(summary.total_entries, 3)
        self.assertEqual(summary.total_violations, 2)
        self.assertEqual(summary.total_fmv_amount, Decimal("453.60"))
        self.assertEqual(summary.total_variance_ratio, Decimal("4.5000"))
        self.assertEqual(summary.total_variance_pct, Decimal("150.00"))

        # Exact Decimal means across all 3 entries:
        # 453.60 / 3 = 151.20; 4.5000 / 3 = 1.5000; 150.00 / 3 = 50.00
        self.assertEqual(summary.mean_fmv_amount, Decimal("151.20"))
        self.assertEqual(summary.mean_variance_ratio, Decimal("1.5000"))
        self.assertEqual(summary.mean_variance_pct, Decimal("50.00"))

        self.assertEqual(list(summary.by_status.keys()), ["FLAGGED", "PASS"])

        pass_bucket: StatusSummary = summary.by_status["PASS"]
        self.assertEqual(pass_bucket.entry_count, 2)
        self.assertEqual(pass_bucket.violation_count, 0)
        self.assertEqual(pass_bucket.total_fmv_amount, Decimal("303.60"))
        self.assertEqual(pass_bucket.total_variance_ratio, Decimal("2.0000"))
        self.assertEqual(pass_bucket.total_variance_pct, Decimal("0.00"))
        self.assertEqual(pass_bucket.mean_fmv_amount, Decimal("151.80"))
        self.assertEqual(pass_bucket.mean_variance_ratio, Decimal("1.0000"))
        self.assertEqual(pass_bucket.mean_variance_pct, Decimal("0.00"))

        flagged_bucket: StatusSummary = summary.by_status["FLAGGED"]
        self.assertEqual(flagged_bucket.entry_count, 1)
        self.assertEqual(flagged_bucket.violation_count, 2)
        self.assertEqual(flagged_bucket.total_fmv_amount, Decimal("150.00"))
        self.assertEqual(flagged_bucket.mean_fmv_amount, Decimal("150.00"))

        self.assertEqual(
            summary.violations_by_rule,
            {
                "NCCI_PTP_UNBUNDLING": 1,
                "PA_SB1071_OUTPATIENT_CAP": 1,
            },
        )

    def test_aggregate_ledger_file_end_to_end_from_written_jsonl(self) -> None:
        scrubber = PIIScrubber(VALID_TEST_SALT)
        fixed_ts = dt.datetime(2026, 12, 13, 11, 33, 0, tzinfo=dt.timezone.utc)
        results = [
            AuditResult(
                claim_id="CLM-A",
                status=ClaimStatus.PASS,
                fmv_amount=Decimal("101.20"),
                variance_ratio=Decimal("1.0000"),
                variance_pct=Decimal("0.00"),
                violations=[],
            ),
            AuditResult(
                claim_id="CLM-B",
                status=ClaimStatus.FLAGGED,
                fmv_amount=Decimal("202.40"),
                variance_ratio=Decimal("2.0000"),
                variance_pct=Decimal("100.00"),
                violations=[
                    AuditViolation(
                        rule_id="PA_SOL_4YR",
                        citation="42 Pa.C.S. § 5525(a)",
                        severity="HIGH",
                        message="Past statutory filing window.",
                    )
                ],
            ),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "mart_source.jsonl"
            write_audit_ledger_jsonl(
                ledger_path,
                results,
                scrubber=scrubber,
                recorded_at=fixed_ts,
            )

            summary = aggregate_ledger_file(ledger_path)

        self.assertEqual(summary.total_entries, 2)
        self.assertEqual(summary.total_violations, 1)
        self.assertEqual(summary.total_fmv_amount, Decimal("303.60"))
        self.assertEqual(summary.total_variance_ratio, Decimal("3.0000"))
        self.assertEqual(summary.total_variance_pct, Decimal("100.00"))
        self.assertEqual(summary.by_status["PASS"].entry_count, 1)
        self.assertEqual(summary.by_status["FLAGGED"].entry_count, 1)
        self.assertEqual(summary.violations_by_rule, {"PA_SOL_4YR": 1})

        parsed_json = json.loads(summary.to_json())
        self.assertEqual(
            Decimal(parsed_json["total_fmv_amount"]), Decimal("303.60")
        )
        self.assertEqual(parsed_json["by_status"]["PASS"]["entry_count"], 1)


if __name__ == "__main__":
    unittest.main()
