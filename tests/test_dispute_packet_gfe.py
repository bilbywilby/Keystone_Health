import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import (  # noqa: E402
    DisputeLineInput,
    build_line_gfe_metadata,
    compile_dispute_packet,
    sanitize_gfe_variance_metadata,
)
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class TestDisputePacketGfeMetadata(unittest.TestCase):
    def test_sanitize_strips_pii_and_identifiers(self) -> None:
        raw = {
            "status": "OVER_ESTIMATE",
            "gfe_amount": Decimal("1000.00"),
            "billed_amount": Decimal("1450.00"),
            "variance_amount": Decimal("450.00"),
            "variance_pct": Decimal("45.00"),
            "ppdr_threshold": Decimal("400.00"),
            "ppdr_eligible": True,
            "provider_npi": "1234567890",
            "line_id": "CLM-9",
            "patient_name": "Jane Doe",
            "member_id": "M999",
            "ssn": "123-45-6789",
        }
        cleaned = sanitize_gfe_variance_metadata(raw)
        self.assertIsNotNone(cleaned)
        assert cleaned is not None
        self.assertEqual(cleaned["variance_amount"], "450.00")
        self.assertTrue(cleaned["ppdr_eligible"])
        for forbidden in ("provider_npi", "line_id", "patient_name", "member_id", "ssn"):
            self.assertNotIn(forbidden, cleaned)

    def test_sanitize_rejects_float_and_non_bool_ppdr(self) -> None:
        with self.assertRaises(TypeError):
            sanitize_gfe_variance_metadata({"variance_amount": 450.0})
        with self.assertRaises(TypeError):
            sanitize_gfe_variance_metadata({"ppdr_eligible": "yes"})

    def test_build_line_gfe_metadata_and_compile_packet(self) -> None:
        report = {
            "ppdr_threshold": "400.00",
            "ppdr_eligible_providers": ["1234567890"],
            "by_provider": {
                "1234567890": {
                    "variance_total": "450.00",
                    "variance_pct": "45.00",
                    "unexpected_line_count": 0,
                    "omitted_line_count": 0,
                }
            },
        }
        line_var = {
            "provider_npi": "1234567890",
            "status": "OVER_ESTIMATE",
            "gfe_amount": "1000.00",
            "billed_amount": "1450.00",
            "variance_amount": "450.00",
            "variance_pct": "45.00",
            "gfe_units": "1.00",
            "billed_units": "1.00",
            "line_id": "L-1",
        }
        meta = build_line_gfe_metadata(report, line_var)
        records = compile_dispute_packet(
            packet_id="pkt_gfe_1",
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
            lines=[DisputeLineInput(
                line_seq=1,
                cpt="27447",
                billed_amount="1450.00",
                fmv_facility_amount="1000.00",
                ceiling_amount="1100.00",
                overcharge_delta="350.00",
                verdict="CRITICAL_OVERCHARGE",
                gfe_variance=meta,
            )],
        )
        # validator still passes
        from med_audit.dispute_packet import render_dispute_packet_jsonl
        vr = validate_jsonl_lines(render_dispute_packet_jsonl(records).splitlines())
        self.assertTrue(vr.ok, vr.errors)
        serialized = records[1]["gfe_variance"]
        self.assertEqual(serialized["provider_variance_total"], "450.00")
        self.assertEqual(serialized["variance_amount"], "450.00")
        self.assertNotIn("provider_npi", serialized)
        self.assertNotIn("line_id", serialized)


if __name__ == "__main__":
    unittest.main()
