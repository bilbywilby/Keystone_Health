import json
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.gfe_adapters import parse_835_claim_records, parse_estimate_csv  # noqa: E402
from med_audit.gfe_variance import compute_gfe_variance  # noqa: E402
from med_audit.dispute_packet import (  # noqa: E402
    DisputeLineInput,
    build_line_gfe_metadata,
    cas_adjustments_to_dicts,
    compile_dispute_packet,
    render_dispute_packet_jsonl,
)
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class EndToEndGfe835PacketTests(unittest.TestCase):
    def test_835_cas_plus_gfe_variance_builds_valid_packet(self) -> None:
        est_csv = "provider_npi,code,units,expected_amount\n1234567890,27447,1,1000.00\n"
        estimates = parse_estimate_csv(est_csv)
        edi = (
            "CLP*CLM77*1*1500.00*900.00*200.00*11*CTRL77~"
            "N1*PE*SURGICAL GRP*XX*1234567890~"
            "SVC*HC:27447:RT*1450.00*700.00**1*L1~"
            "CAS*CO*45*300.00*1*236*50.00*1~"
            "CAS*PR*1*100.00*1~"
        )
        recs = parse_835_claim_records(edi)
        self.assertEqual(len(recs), 1)
        claim_lines = [r.line for r in recs]
        report = compute_gfe_variance(estimates, claim_lines)
        self.assertIn("1234567890", report.ppdr_eligible_providers)

        line_inputs = []
        for i, rec in enumerate(recs, start=1):
            # find matching line variance by code
            lv = next(l for l in report.lines if l.code == rec.line.code)
            gfe_meta = build_line_gfe_metadata(report.to_dict(), lv.to_dict())
            cas = cas_adjustments_to_dicts(rec.cas_adjustments)
            line_inputs.append(DisputeLineInput(
                line_seq=i,
                cpt=rec.line.code,
                billed_amount=str(rec.line.billed_amount),
                fmv_facility_amount="1000.00",
                ceiling_amount="1100.00",
                overcharge_delta="350.00",
                verdict="CRITICAL_OVERCHARGE",
                modifiers=rec.line.modifiers,
                gfe_variance=gfe_meta,
                cas_adjustments=cas,
            ))

        records = compile_dispute_packet(
            packet_id="pkt_e2e_1",
            created_utc="2026-12-30T00:00:00Z",
            salt=b"salt",
            patient_id="P1",
            claim_id="CLM77",
            rating_area="RA8",
            service_date="2026-06-15",
            coverage_context="SELF_PAY_CASH",
            baseline_hashes={
                "pfs_sha256": "sha256:" + "1" * 64,
                "ncci_sha256": "sha256:" + "2" * 64,
                "cash_table_sha256": "sha256:" + "3" * 64,
            },
            lines=line_inputs,
        )
        jsonl = render_dispute_packet_jsonl(records)
        vr = validate_jsonl_lines(jsonl.splitlines())
        self.assertTrue(vr.ok, vr.errors)

        line = records[1]
        self.assertEqual(line["gfe_variance"]["ppdr_eligible"], True)
        self.assertEqual(line["cas_checklist"]["group_totals"]["CO"], "350.00")
        self.assertEqual(line["cas_checklist"]["group_totals"]["PR"], "100.00")
        # CO+PR with no OA => appeal route (PPDR eligibility alone doesn't force IDR without OA/IDR codes)
        self.assertEqual(line["cas_checklist"]["route"], "APPEAL")
        # no PII
        blob = json.dumps(records)
        for token in ("1234567890", "SURGICAL GRP", "Jane", "MRN"):
            self.assertNotIn(token, blob)


if __name__ == "__main__":
    unittest.main()
