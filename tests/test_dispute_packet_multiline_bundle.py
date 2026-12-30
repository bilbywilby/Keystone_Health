import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import (  # noqa: E402
    DisputeLineInput,
    compile_dispute_packet,
    render_cover_letter,
    render_ledger_slice_jsonl,
    write_dispute_packet_bundle,
)
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class MultiLineBundleParityTests(unittest.TestCase):
    def _records(self):
        return compile_dispute_packet(
            packet_id="pkt_multi",
            created_utc="2026-12-30T00:00:00Z",
            salt=b"salt",
            patient_id="P1",
            claim_id="C1",
            rating_area="RA8",
            service_date="2026-06-15",
            coverage_context="SELF_PAY_CASH",
            baseline_hashes={
                "pfs_sha256": "sha256:" + "1" * 64,
                "ncci_sha256": "sha256:" + "2" * 64,
                "cash_table_sha256": "sha256:" + "3" * 64,
            },
            lines=[
                DisputeLineInput(
                    line_seq=1, cpt="27447", billed_amount="1450.00", fmv_facility_amount="1000.00",
                    ceiling_amount="1100.00", overcharge_delta="350.00", verdict="CRITICAL_OVERCHARGE",
                    gfe_variance={"status": "OVER_ESTIMATE", "gfe_amount": "1000.00", "billed_amount": "1450.00",
                                  "variance_amount": "450.00", "ppdr_eligible": True},
                    cas_adjustments=({"group_code": "OA", "reason_code": "94", "amount": "450.00"},),
                ),
                DisputeLineInput(
                    line_seq=2, cpt="99214", billed_amount="200.00", fmv_facility_amount="180.00",
                    ceiling_amount="198.00", overcharge_delta="2.00", verdict="POTENTIAL_AUDIT",
                    ncci={"ptp_edit": True, "modifier_indicator": "0"},
                    cas_adjustments=({"group_code": "CO", "reason_code": "45", "amount": "50.00"},),
                ),
            ],
        )

    def test_mixed_lines_totals_and_hash_chain(self) -> None:
        records = self._records()
        header = records[0]
        self.assertEqual(header["totals"]["line_count"], 2)
        self.assertEqual(header["totals"]["flagged_line_count"], 2)
        self.assertEqual(header["totals"]["billed_total"], "1650.00")
        self.assertEqual(header["totals"]["disputed_delta_total"], "352.00")
        # per-line hashes present (deterministic)
        self.assertTrue(str(records[1].get('line_sha256','')).startswith('sha256:'))
        self.assertTrue(str(records[2].get('line_sha256','')).startswith('sha256:'))
        self.assertNotEqual(records[1]['line_sha256'], records[2]['line_sha256'])
        # per-line cas/gfe present
        self.assertEqual(records[1]["cas_checklist"]["route"], "IDR")
        self.assertTrue(records[1]["gfe_variance"]["ppdr_eligible"])
        self.assertEqual(records[2]["cas_checklist"]["route"], "APPEAL")
        self.assertIsNone(records[2]["gfe_variance"])
        # validator
        vr = validate_jsonl_lines([json.dumps(r) for r in records])
        self.assertTrue(vr.ok, vr.errors)

    def test_bundle_cover_and_ledger_parity(self) -> None:
        records = self._records()
        with tempfile.TemporaryDirectory() as td:
            paths = write_dispute_packet_bundle(td, records)
            cover = Path(paths["cover_letter.md"]).read_text()
            ledger = Path(paths["ledger_slice.jsonl"]).read_text().strip().splitlines()
            self.assertIn("Line 1: CPT 27447", cover)
            self.assertIn("Line 2: CPT 99214", cover)
            self.assertIn("Flagged lines (audit/overcharge): 2", cover)
            self.assertIn("cas_route=IDR", cover)
            self.assertIn("ppdr=True", cover)
            self.assertIn("cas_route=APPEAL", cover)
            self.assertEqual(len(ledger), 2)
            rows = [json.loads(l) for l in ledger]
            self.assertEqual(rows[0]["line_sha256"], records[1]["line_sha256"])
            self.assertEqual(rows[1]["line_sha256"], records[2]["line_sha256"])
            self.assertEqual(rows[0]["cas_route"], "IDR")
            self.assertEqual(rows[0]["ppdr_eligible"], True)
            self.assertEqual(rows[0]["gfe_variance_amount"], "450.00")
            self.assertEqual(rows[1]["cas_route"], "APPEAL")
            self.assertIsNone(rows[1]["ppdr_eligible"])
            # manifest verifies
            manifest = Path(paths["MANIFEST.sha256"]).read_text().strip().splitlines()
            for line in manifest:
                h, name = line.split("  ", 1)
                got = hashlib.sha256((Path(td)/name).read_bytes()).hexdigest()
                self.assertEqual(got, h)


if __name__ == "__main__":
    unittest.main()
