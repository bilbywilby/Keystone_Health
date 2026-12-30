"""Unit tests for Project BLACKBOX reconstruction and PA/Federal reference datasets."""

from __future__ import annotations

import sys
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.blackbox import parse_forensic_documents, reconstruct_timeline
from med_audit.engine import ForensicAuditEngine
from med_audit.models import RawClaimInput
from med_audit.reference_data import load_all_reference_data, lookup_mpfs_benchmark


class TestBlackboxAndReference(unittest.TestCase):
    def test_all_67_pa_counties_mapped_without_duplicates(self) -> None:
        ref = load_all_reference_data()
        areas = ref["pa_rating_areas"]["rating_areas"]
        self.assertEqual(len(areas), 9)
        counties: list[str] = []
        for ra_data in areas.values():
            counties.extend(ra_data["counties"])
        self.assertEqual(len(counties), 67)
        self.assertEqual(len(set(counties)), 67)

    def test_mpfs_auto_lookup_in_engine(self) -> None:
        self.assertEqual(lookup_mpfs_benchmark("99284"), Decimal("124.50"))
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="MPFS-AUTO-1",
            audit_date=date(2026, 12, 30),
            state="PA",
            cpt_code="99284",
            billed_amount=Decimal("600.00"),
            demanded_amount=Decimal("600.00"),
        )
        report, _ = engine.audit(raw)
        self.assertEqual(report.financial_summary["mpfs_benchmark_amount"], "124.50")
        ids = {f.rule_id for f in report.findings}
        self.assertIn("variance_mpfs_critical_overcharge", ids)
        self.assertIn("variance_mpfs_markup_outlier", ids)

    def test_blackbox_timeline_contradictions_and_missing_records(self) -> None:
        raw_docs = [
            {
                "doc_id": "D-2",
                "doc_type": "payment_record",
                "event_date": "2026-10-10",
                "source": "patient_bank",
                "payment_amount": "200.00",
                "citation": "Check #104",
            },
            {
                "doc_id": "D-1",
                "doc_type": "bill",
                "event_date": "2026-10-01",
                "source": "provider_portal",
                "stated_balance": "1000.00",
                "qpa_disclosed": False,
                "citation": "Stmt 1",
            },
            {
                "doc_id": "D-3",
                "doc_type": "collection_notice",
                "event_date": "2026-10-25",
                "source": "collector_letter",
                "stated_balance": "1000.00",
                "carc_code": "PR-204",
                "citation": "Col Notice 1",
            },
        ]
        docs = parse_forensic_documents(raw_docs)
        report = reconstruct_timeline("BB-CASE-1", docs)

        self.assertEqual([t["doc_id"] for t in report.timeline], ["D-1", "D-2", "D-3"])
        c_types = {c.finding_type for c in report.contradictions}
        self.assertIn("uncredited_payment", c_types)

        missing_types = {m["missing_doc_type"] for m in report.missing_records}
        self.assertIn("eob", missing_types)
        self.assertIn("abn", missing_types)
        self.assertIn("qpa_certification", missing_types)
        self.assertIn("not legal determinations", report.guardrail)
        self.assertGreaterEqual(report.confidence_score, 0.10)
        self.assertLessEqual(report.confidence_score, 0.99)


if __name__ == "__main__":
    unittest.main()
