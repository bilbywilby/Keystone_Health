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
    _normalize_signing_seed_hex,
    compile_dispute_packet,
    compile_from_audit_report,
    write_dispute_packet_bundle,
)
from med_audit.ed25519_attestation import sign_manifest, verify_manifest_signature  # noqa: E402

# RFC 8032 test vector 2 seed (public)
SEED_HEX = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"
SEED_HEX_3 = "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7"


class AttestationHardeningTests(unittest.TestCase):
    def test_normalize_signing_seed_hex(self) -> None:
        self.assertIsNone(_normalize_signing_seed_hex(None))
        self.assertIsNone(_normalize_signing_seed_hex(""))
        self.assertIsNone(_normalize_signing_seed_hex("   "))
        self.assertEqual(_normalize_signing_seed_hex("  " + SEED_HEX.upper() + "  "), SEED_HEX.upper())
        with self.assertRaises(ValueError):
            _normalize_signing_seed_hex("abcd")  # too short
        with self.assertRaises(ValueError):
            _normalize_signing_seed_hex("zz" * 32)  # bad hex
        with self.assertRaises(ValueError):
            _normalize_signing_seed_hex("00" * 31)  # wrong length

    def test_manifest_signature_verifies_against_unmutated_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            manifest = d / "MANIFEST.sha256"
            manifest.write_text("abc  file.txt\n", encoding="utf-8")
            sig = d / "MANIFEST.sha256.ed25519.json"
            sign_manifest(manifest, bytes.fromhex(SEED_HEX), sig, key_id="key-2026-01")
            self.assertTrue(verify_manifest_signature(manifest, sig))
            # mutate manifest -> verify fails
            manifest.write_text("abc  file.txt\ntampered\n", encoding="utf-8")
            self.assertFalse(verify_manifest_signature(manifest, sig))

    def test_key_id_rotation_metadata_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            manifest = d / "MANIFEST.sha256"
            manifest.write_text("abc  file.txt\n", encoding="utf-8")
            sig = d / "MANIFEST.sha256.ed25519.json"
            sign_manifest(manifest, bytes.fromhex(SEED_HEX), sig, key_id="key-2026-01")
            payload = json.loads(sig.read_text())
            self.assertEqual(payload["key_id"], "key-2026-01")
            # correct key id
            self.assertTrue(verify_manifest_signature(manifest, sig, expected_key_id="key-2026-01"))
            # wrong key id (rotation/deny old id)
            self.assertFalse(verify_manifest_signature(manifest, sig, expected_key_id="key-2027-01"))
            # wrong pinned pubkey
            self.assertFalse(verify_manifest_signature(manifest, sig, expected_public_key_hex="00" * 32))
            # correct pubkey pin
            self.assertTrue(verify_manifest_signature(manifest, sig, expected_public_key_hex=payload["public_key_hex"]))

    def test_default_ncci_summary_present_when_no_db(self) -> None:
        report = {"case_id": "C1", "date_of_service": "2026-11-15", "cpt_code": "99213",
                  "financial_summary": {"billed_amount": "100.00", "mpfs_benchmark_amount": "80.00"}}
        recs = compile_from_audit_report(report, created_utc="2026-01-01T00:00:00Z", salt=b"s",
                                          patient_id="p", claim_id="c")
        self.assertEqual(recs[0]["ncci_summary"]["enabled"], False)
        self.assertEqual(recs[0]["ncci_summary"]["bundled_pair_count"], 0)

    def test_compile_dispute_packet_accepts_ncci_summary(self) -> None:
        records = compile_dispute_packet(
            packet_id="p", created_utc="2026-01-01T00:00:00Z", salt=b"s", patient_id="p", claim_id="c",
            rating_area="RA1", service_date="2026-01-01", coverage_context="SELF_PAY_CASH",
            baseline_hashes={"pfs_sha256":"sha256:"+"1"*64,"ncci_sha256":"sha256:"+"2"*64,"cash_table_sha256":"sha256:"+"3"*64},
            lines=[DisputeLineInput(line_seq=1,cpt="99213",billed_amount="100.00")],
            ncci_summary={"enabled": False, "bundled_pair_count": 0, "bypassed_pair_count": 0, "unresolved_bundled_count": 0, "override_modifiers_present": []},
        )
        self.assertIn("ncci_summary", records[0])

    def test_bundle_rejects_invalid_seed_and_signs_with_key_id(self) -> None:
        records = compile_dispute_packet(
            packet_id="p", created_utc="2026-01-01T00:00:00Z", salt=b"s", patient_id="p", claim_id="c",
            rating_area="RA1", service_date="2026-01-01", coverage_context="SELF_PAY_CASH",
            baseline_hashes={"pfs_sha256":"sha256:"+"1"*64,"ncci_sha256":"sha256:"+"2"*64,"cash_table_sha256":"sha256:"+"3"*64},
            lines=[DisputeLineInput(line_seq=1,cpt="99213",billed_amount="100.00")],
        )
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                write_dispute_packet_bundle(td, records, signing_seed_hex="bad")
        with tempfile.TemporaryDirectory() as td:
            out = write_dispute_packet_bundle(td, records, signing_seed_hex=SEED_HEX, signing_key_id="key-2026-01")
            sig = Path(out["MANIFEST.sha256.ed25519.json"])
            payload = json.loads(sig.read_text())
            self.assertEqual(payload["key_id"], "key-2026-01")
            self.assertTrue(verify_manifest_signature(Path(out["MANIFEST.sha256"]), sig, expected_key_id="key-2026-01"))


if __name__ == "__main__":
    unittest.main()
