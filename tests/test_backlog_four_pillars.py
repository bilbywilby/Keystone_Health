"""Unit tests for NCCI PTP index, GFE drift/HTML table parser, Ed25519 RFC 8032, and ledger."""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.ed25519_attestation import (  # noqa: E402
    ed25519_public_from_seed,
    ed25519_sign,
    ed25519_verify,
    sign_manifest,
    verify_manifest_signature,
)
from med_audit.escalation_ledger import append_transition, consolidate_bills  # noqa: E402
from med_audit.gfe_drift_audit import AdversarialTableParser, compute_gfe_drift  # noqa: E402
from med_audit.ncci_ptp_index import check_pair, ingest_ncci_zip  # noqa: E402


class BacklogFourPillarsTests(unittest.TestCase):
    def test_ncci_zip_ingest_and_effective_date(self) -> None:
        # Real CPT pair example: 45380 (colonoscopy with biopsy) vs 45378 (diagnostic colonoscopy)
        csv_data = (
            "Col1\tCol2\tEffective\tDeletion\tModifier\tModInd\n"
            "45380\t45378\t20260101\t99991231\t0\t0\n"
            "99214\t99213\t20260101\t20260630\t1\t1\n"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zpath = root / "ccipra_v330r0.zip"
            dbpath = root / "ncci.sqlite"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("ccipra_v330r0.txt", csv_data)
            count = ingest_ncci_zip(zpath, dbpath, setting="practitioner", version="v330r0")
            self.assertEqual(count, 2)
            hit = check_pair(dbpath, "45380", "45378", "20261230", setting="practitioner")
            self.assertTrue(hit["bundled"])
            expired = check_pair(dbpath, "99214", "99213", "20261230", setting="practitioner")
            self.assertFalse(expired["bundled"])

    def test_gfe_drift_and_adversarial_html(self) -> None:
        drift = compute_gfe_drift(
            gfe_lines=[("45378", 125000), ("00812", 42000)],
            billed_lines=[("45378", 172000), ("99214", 24000)],
            paid_lines=[("45378", 90000)],
        )
        by_code = {d.cpt_code: d for d in drift}
        self.assertEqual(by_code["45378"].status, "OVER_GFE")
        self.assertEqual(by_code["45378"].delta_cents, 47000)
        self.assertEqual(by_code["00812"].status, "UNBILLED")
        self.assertEqual(by_code["99214"].status, "UNESTIMATED")

        html = (
            "<table><tr><th colspan='2'>Summary</th></tr>"
            "<tr><td rowspan='2'>45378</td><td>$1,250.00"
            "<tr><td>$1,720.00</td></tr></table>"
        )
        parser = AdversarialTableParser()
        parser.feed(html)
        self.assertEqual(parser.tables[0][0][0], "Summary")
        self.assertEqual(parser.tables[0][1][0], "45378")
        self.assertEqual(parser.tables[0][2][0], "45378")

    def test_rfc8032_vectors_and_manifest_sign(self) -> None:
        # RFC 8032 Section 7.1 Test Vector 2
        seed = bytes.fromhex("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb")
        expected_pub = bytes.fromhex("3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c")
        msg = bytes([0x72])
        expected_sig = bytes.fromhex(
            "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
            "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"
        )
        self.assertEqual(ed25519_public_from_seed(seed), expected_pub)
        sig = ed25519_sign(seed, msg)
        self.assertEqual(sig, expected_sig)
        self.assertTrue(ed25519_verify(expected_pub, msg, sig))
        self.assertFalse(ed25519_verify(expected_pub, b"tampered", sig))

        # RFC 8032 Section 7.1 Test Vector 3
        seed3 = bytes.fromhex("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7")
        pub3 = bytes.fromhex("fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025")
        msg3 = bytes.fromhex("af82")
        sig3 = bytes.fromhex(
            "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac"
            "18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a"
        )
        self.assertEqual(ed25519_public_from_seed(seed3), pub3)
        self.assertEqual(ed25519_sign(seed3, msg3), sig3)
        self.assertTrue(ed25519_verify(pub3, msg3, sig3))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = root / "MANIFEST.sha256"
            sig_file = root / "MANIFEST.sha256.ed25519.json"
            manifest.write_text("deadbeef  a.txt\n", encoding="utf-8")
            sign_manifest(manifest, seed, sig_file)
            self.assertTrue(verify_manifest_signature(manifest, sig_file))

    def test_escalation_ledger_and_consolidation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "escalation.jsonl"
            e1 = append_transition(ledger, "ENC-1", "RA4", "AUDITED", 25000, "2026-12-30T00:00:00Z")
            e2 = append_transition(ledger, "ENC-1", "RA4", "MULTI_BILL_CONSOLIDATED", 25000, "2026-12-30T00:05:00Z")
            self.assertEqual(e2.prev_hash, e1.entry_hash)
            consolidated = consolidate_bills(
                [
                    {"encounter_id": "ENC-1", "rating_area": "RA4", "disputed_cents": 25000},
                    {"encounter_id": "ENC-2", "rating_area": "RA4", "disputed_cents": 22000},
                ]
            )
            self.assertEqual(consolidated["consolidated_disputed_cents"], 47000)
            self.assertTrue(consolidated["ppdr_400_threshold_met"])


if __name__ == "__main__":
    unittest.main()
