import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import DisputeLineInput, compile_dispute_packet, write_dispute_packet_bundle  # noqa: E402
from med_audit.ed25519_attestation import verify_manifest_signature  # noqa: E402


class BundleNcciAndSigningTests(unittest.TestCase):
    def test_bundle_cover_ledger_ncci_and_optional_signature(self) -> None:
        records = compile_dispute_packet(
            packet_id="pkt_ncci",
            created_utc="2026-12-30T00:00:00Z",
            salt=b"salt",
            patient_id="P1",
            claim_id="C1",
            rating_area="RA8",
            service_date="2026-11-15",
            coverage_context="SELF_PAY_CASH",
            baseline_hashes={
                "pfs_sha256": "sha256:" + "1" * 64,
                "ncci_sha256": "sha256:" + "2" * 64,
                "cash_table_sha256": "sha256:" + "3" * 64,
            },
            lines=[DisputeLineInput(
                line_seq=1, cpt="45380", billed_amount="500.00",
                ncci_flags=({"peer_code":"45378","col1":"45380","col2":"45378","modifier_ind":"1","status":"BYPASSED_BY_MODIFIER"},),
            )],
        )
        # inject header summary as compile_from_audit_report would
        records[0]["ncci_summary"] = {
            "enabled": True, "setting": "practitioner", "bundled_pair_count": 1,
            "bypassed_pair_count": 1, "unresolved_bundled_count": 0, "override_modifiers_present": ["XS"],
        }
        seed_hex = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"  # RFC8032 vector 2 seed
        with tempfile.TemporaryDirectory() as td:
            out = write_dispute_packet_bundle(td, records, signing_seed_hex=seed_hex)
            cover = Path(out["cover_letter.md"]).read_text()
            self.assertIn("## NCCI PTP Summary", cover)
            self.assertIn("Bundled pairs: 1", cover)
            ledger_rows = [json.loads(l) for l in Path(out["ledger_slice.jsonl"]).read_text().splitlines() if l.strip()]
            self.assertEqual(ledger_rows[0]["ncci_ptp_flag_count"], 1)
            sig_path = Path(out["MANIFEST.sha256.ed25519.json"])
            self.assertTrue(sig_path.exists())
            self.assertTrue(verify_manifest_signature(Path(out["MANIFEST.sha256"]), sig_path))
            # signature file must NOT be in manifest
            manifest = Path(out["MANIFEST.sha256"]).read_text()
            self.assertNotIn("MANIFEST.sha256.ed25519.json", manifest)


if __name__ == "__main__":
    unittest.main()
