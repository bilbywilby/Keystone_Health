from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import DisputeLineInput, compile_dispute_packet, render_dispute_packet_jsonl  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class DisputePacketCompilerTests(unittest.TestCase):
    def _baseline(self) -> dict[str, str]:
        return {
            "pfs_sha256": "sha256:" + "1" * 64,
            "ncci_sha256": "sha256:" + "2" * 64,
            "cash_table_sha256": "sha256:" + "3" * 64,
        }

    def test_compiled_packet_passes_validator(self) -> None:
        records = compile_dispute_packet(
            packet_id="pkt_ra3_001",
            created_utc="2026-12-30T19:16:00Z",
            salt=b"test-salt",
            patient_id="MRN-001",
            claim_id="CLM-001",
            rating_area="RA3",
            service_date="2026-06-15",
            coverage_context="SELF_PAY_CASH",
            baseline_hashes=self._baseline(),
            lines=[
                DisputeLineInput(
                    line_seq=1,
                    cpt="99284",
                    billed_amount="2850.00",
                    posted_cash_price="1900.00",
                    fmv_facility_amount="116.36",
                    ceiling_amount="2090.00",
                    overcharge_delta="760.00",
                    variance_pct="36.36",
                    verdict="CRITICAL_OVERCHARGE",
                    pos="23",
                    is_facility=True,
                    ceiling_anchor="CASH_PLUS_10",
                    statutory_hooks=("PA_ACT_252_2023_DISCLOSURE",),
                    dispute_action="STRIKE_OR_BUNDLE_AND_REPRICE",
                ),
            ],
        )
        jsonl = render_dispute_packet_jsonl(records)
        report = validate_jsonl_lines(jsonl.splitlines())
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(report.header_count, 1)
        self.assertEqual(report.line_dispute_count, 1)

    def test_unknown_context_strips_statutory_hooks(self) -> None:
        records = compile_dispute_packet(
            packet_id="pkt_ra1_002",
            created_utc="2026-12-30T19:16:00Z",
            salt=b"test-salt",
            patient_id="MRN-002",
            claim_id="CLM-002",
            rating_area="RA1",
            service_date="2026-06-15",
            coverage_context="UNKNOWN",
            baseline_hashes=self._baseline(),
            lines=[
                DisputeLineInput(
                    line_seq=1,
                    cpt="99284",
                    billed_amount="100.00",
                    fmv_facility_amount="116.36",
                    ceiling_amount="128.00",
                    overcharge_delta="0.00",
                    variance_pct="0.00",
                    verdict="PASS",
                    statutory_hooks=("NSA_45CFR149_CHECK",),
                ),
            ],
        )
        report = validate_jsonl_lines(render_dispute_packet_jsonl(records).splitlines())
        self.assertTrue(report.ok, report.errors)
        line = records[1]
        self.assertEqual(line["statutory_hooks"], [])

    def test_hmac_ids_are_deterministic_and_no_raw_pii(self) -> None:
        records = compile_dispute_packet(
            packet_id="pkt_ra8_003",
            created_utc="2026-12-30T19:16:00Z",
            salt=b"salt-a",
            patient_id="  MRN-7788  ",
            claim_id="CLM-7788",
            rating_area="RA8",
            service_date="2026-06-15",
            coverage_context="SELF_PAY_CASH",
            baseline_hashes=self._baseline(),
            lines=[DisputeLineInput(line_seq=1, cpt="99213", billed_amount="200.00", fmv_facility_amount="91.03", ceiling_amount="100.13", overcharge_delta="99.87", verdict="POTENTIAL_AUDIT")],
        )
        text = render_dispute_packet_jsonl(records)
        self.assertNotIn("MRN-7788", text)
        self.assertNotIn("CLM-7788", text)
        self.assertEqual(records[0]["patient_hmac_id"], records[1]["patient_hmac_id"])
        # normalization
        records2 = compile_dispute_packet(
            packet_id="pkt_ra8_003", created_utc="2026-12-30T19:16:00Z", salt=b"salt-a",
            patient_id="MRN-7788", claim_id="CLM-7788", rating_area="RA8", service_date="2026-06-15",
            coverage_context="SELF_PAY_CASH", baseline_hashes=self._baseline(),
            lines=[DisputeLineInput(line_seq=1, cpt="99213", billed_amount="200.00", fmv_facility_amount="91.03", ceiling_amount="100.13", overcharge_delta="99.87", verdict="POTENTIAL_AUDIT")],
        )
        self.assertEqual(records[0]["patient_hmac_id"], records2[0]["patient_hmac_id"])


if __name__ == "__main__":
    unittest.main()
