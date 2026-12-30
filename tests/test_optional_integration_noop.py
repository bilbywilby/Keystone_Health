import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import DisputeLineInput, compile_dispute_packet, compile_from_audit_report, write_dispute_packet_bundle  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class OptionalIntegrationNoopTests(unittest.TestCase):
    def test_compile_from_audit_report_noop_without_ncci_db(self) -> None:
        report = {"case_id": "C1", "date_of_service": "2026-11-15", "cpt_code": "99213",
                  "financial_summary": {"billed_amount": "100.00", "mpfs_benchmark_amount": "80.00"}}
        recs = compile_from_audit_report(report, created_utc="2026-01-01T00:00:00Z", salt=b"s",
                                          patient_id="p", claim_id="c", ncci_db_path=None)
        vr = validate_jsonl_lines([__import__("json").dumps(r) for r in recs])
        self.assertTrue(vr.ok, vr.errors)
        self.assertIn("ncci_summary", recs[0])
        self.assertEqual(recs[0]["ncci_summary"]["enabled"], False)
        self.assertEqual(recs[0]["ncci_summary"]["bundled_pair_count"], 0)

    def test_bundle_noop_without_signing_seed(self) -> None:
        records = compile_dispute_packet(
            packet_id="p", created_utc="2026-01-01T00:00:00Z", salt=b"s", patient_id="p", claim_id="c",
            rating_area="RA1", service_date="2026-01-01", coverage_context="SELF_PAY_CASH",
            baseline_hashes={"pfs_sha256":"sha256:"+"1"*64,"ncci_sha256":"sha256:"+"2"*64,"cash_table_sha256":"sha256:"+"3"*64},
            lines=[DisputeLineInput(line_seq=1,cpt="99213",billed_amount="100.00")],
        )
        with tempfile.TemporaryDirectory() as td:
            out = write_dispute_packet_bundle(td, records, signing_seed_hex=None)
            self.assertIn("MANIFEST.sha256", out)
            self.assertNotIn("MANIFEST.sha256.ed25519.json", out)
            self.assertFalse((Path(td)/"MANIFEST.sha256.ed25519.json").exists())


if __name__ == "__main__":
    unittest.main()
