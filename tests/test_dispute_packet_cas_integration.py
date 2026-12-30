import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import DisputeLineInput, compile_dispute_packet  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class TestCompileDisputePacketCasIntegration(unittest.TestCase):
    def test_attaches_cas_checklist_and_propagates_ppdr_eligible(self) -> None:
        records = compile_dispute_packet(
            packet_id="pkt_cas_1",
            created_utc="2026-12-30T00:00:00Z",
            salt=b"salt",
            patient_id="P1",
            claim_id="CASE-CAS-1",
            rating_area="RA8",
            service_date="2026-06-15",
            coverage_context="SELF_PAY_CASH",
            baseline_hashes={
                "pfs_sha256": "sha256:" + "1" * 64,
                "ncci_sha256": "sha256:" + "2" * 64,
                "cash_table_sha256": "sha256:" + "3" * 64,
            },
            lines=[DisputeLineInput(
                line_seq=1,
                cpt="27447",
                billed_amount="1450.00",
                fmv_facility_amount="1000.00",
                ceiling_amount="1100.00",
                overcharge_delta="350.00",
                verdict="CRITICAL_OVERCHARGE",
                gfe_variance={
                    "status": "OVER_ESTIMATE",
                    "gfe_amount": "1000.00",
                    "billed_amount": "1450.00",
                    "variance_amount": "450.00",
                    "ppdr_eligible": True,
                    "patient_name": "Jane Doe",
                },
                cas_adjustments=(
                    {"group_code": "OA", "reason_code": "94", "amount": "450.00", "member_id": "MEM-001", "ssn": "123-45-6789"},
                    {"group_code": "CO", "reason_code": "45", "amount": "100.00", "provider_npi": "1234567890"},
                ),
            )],
        )
        out_line = records[1]
        checklist = out_line["cas_checklist"]
        self.assertIsNotNone(checklist)
        self.assertEqual(checklist["route"], "BOTH")
        self.assertEqual(checklist["group_totals"], {"CO": "100.00", "OA": "450.00", "PR": "0.00"})
        self.assertIn("Signed PPDR initiation package referencing GFE line variance", checklist["idr_items"])
        blob = json.dumps(records)
        for leaked in ("Jane Doe", "MEM-001", "123-45-6789", "1234567890"):
            self.assertNotIn(leaked, blob)
        vr = validate_jsonl_lines([json.dumps(r) for r in records])
        self.assertTrue(vr.ok, vr.errors)

    def test_omits_cas_checklist_when_no_adjustments(self) -> None:
        records = compile_dispute_packet(
            packet_id="pkt_cas_2",
            created_utc="2026-12-30T00:00:00Z",
            salt=b"salt",
            patient_id="P1",
            claim_id="CASE-CAS-2",
            rating_area="RA8",
            service_date="2026-06-15",
            coverage_context="SELF_PAY_CASH",
            baseline_hashes={
                "pfs_sha256": "sha256:" + "1" * 64,
                "ncci_sha256": "sha256:" + "2" * 64,
                "cash_table_sha256": "sha256:" + "3" * 64,
            },
            lines=[DisputeLineInput(line_seq=1, cpt="99213", billed_amount="120.00")],
        )
        self.assertIsNone(records[1]["cas_checklist"])


if __name__ == "__main__":
    unittest.main()
