import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import compile_from_audit_report, render_dispute_packet_jsonl  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class FromAuditGfePropagationTests(unittest.TestCase):
    def test_propagates_gfe_and_cas_from_report_line(self) -> None:
        report = {
            "case_id": "CASE1",
            "date_of_service": "2026-06-15",
            "financial_summary": {"billed_amount": "1450.00", "mpfs_benchmark_amount": "1000.00"},
            "cpt_code": "27447",
            "line_disputes": [{
                "line_seq": 1,
                "cpt": "27447",
                "billed_amount": "1450.00",
                "fmv_facility_amount": "1000.00",
                "gfe_variance": {
                    "status": "OVER_ESTIMATE",
                    "gfe_amount": "1000.00",
                    "billed_amount": "1450.00",
                    "variance_amount": "450.00",
                    "ppdr_eligible": True,
                },
                "cas_adjustments": [
                    {"group_code": "OA", "reason_code": "94", "amount": "450.00", "member_id": "SECRET"},
                ],
            }],
        }
        records = compile_from_audit_report(
            report, created_utc="2026-12-30T00:00:00Z", salt=b"salt",
            patient_id="P1", claim_id="C1", coverage_context="SELF_PAY_CASH",
        )
        vr = validate_jsonl_lines(render_dispute_packet_jsonl(records).splitlines())
        self.assertTrue(vr.ok, vr.errors)
        line = records[1]
        self.assertEqual(line["gfe_variance"]["variance_amount"], "450.00")
        self.assertEqual(line["cas_checklist"]["route"], "IDR")
        blob = render_dispute_packet_jsonl(records)
        self.assertNotIn("SECRET", blob)


if __name__ == "__main__":
    unittest.main()
