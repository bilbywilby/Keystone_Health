import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from med_audit.blackbox import parse_forensic_documents, reconstruct_timeline


class TestBlackbox(unittest.TestCase):
    def test_reconstruct_timeline_detects_uncredited_payment(self):
        docs = parse_forensic_documents([
            {"doc_id": "B1", "doc_type": "bill", "event_date": "2026-01-01", "source": "hospital", "stated_balance": "500.00"},
            {"doc_id": "P1", "doc_type": "payment_record", "event_date": "2026-01-15", "source": "patient", "payment_amount": "100.00"},
            {"doc_id": "B2", "doc_type": "bill", "event_date": "2026-02-01", "source": "hospital", "stated_balance": "450.00"},
        ])
        report = reconstruct_timeline("CASE-1", docs)
        self.assertEqual(report.case_id, "CASE-1")
        self.assertEqual(len(report.timeline), 3)
        self.assertTrue(any(c.finding_type == "uncredited_payment" for c in report.contradictions))
        self.assertTrue(0.1 <= report.confidence_score <= 0.99)
        d = report.to_dict()
        self.assertIn("guardrail", d)
        self.assertEqual(len(d["timeline"]), 3)


if __name__ == "__main__":
    unittest.main()
