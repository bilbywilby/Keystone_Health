import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import evaluate_line_ncci_bundles  # noqa: E402
from med_audit.gfe_adapters import parse_835_claim_records  # noqa: E402
from med_audit.ncci_ptp_index import ingest_ncci_zip  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402

SEED_HEX = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"


class AdversarialEdgeTests(unittest.TestCase):
    def test_malformed_partial_835_does_not_crash(self) -> None:
        # truncated / partial segments should not crash parser; may yield 0+ records
        junk = "ISA*00*          *00*          ~GS*HP~ST*835*0001~CLP*ABC*1*0*0**~SE*3*0001~GE*1*1~IEA*1*000000001~"
        recs = parse_835_claim_records(junk)
        self.assertIsInstance(recs, list)
        # missing NPI/name segments -> deterministic ValueError (fail-closed contract)
        with self.assertRaises(ValueError):
            parse_835_claim_records("SVC*HC:99213*100*50~CAS*CO*45*20~")

    def test_modifier_combos_and_duplicate_pairing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            z = root/"z.zip"
            with zipfile.ZipFile(z,"w") as zf:
                zf.writestr("f.txt","Col1\tCol2\tEffective\tDeletion\tModifier\tModInd\n45380\t45378\t20260101\t99991231\t1\t1\n")
            db = root/"ncci.sqlite"
            ingest_ncci_zip(z, db, setting="practitioner", version="v1")
            # duplicate lines / multiple modifier combos
            lines = [
                {"cpt_code":"45380","modifiers":["59","XE"],"dos":"2026-11-15"},
                {"cpt_code":"45378","modifiers":[],"dos":"2026-11-15"},
                {"cpt_code":"45380","modifiers":["XP"],"dos":"2026-11-15"}, # duplicate code
            ]
            out, summary = evaluate_line_ncci_bundles(lines, db)
            self.assertTrue(summary["bundled_pair_count"] >= 1)
            # ensure all findings have status
            for l in out:
                for f in l.get("ncci_bundles", []):
                    self.assertIn(f["status"], {"BYPASSED_BY_MODIFIER","BUNDLED_UNRESOLVED"})

    def test_zero_amounts_and_golden_e2e_bundle_with_sidecar(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = root/"r.json"
            report.write_text(json.dumps({
                "case_id":"C-EDGE","date_of_service":"2026-11-15","cpt_code":"99213",
                "financial_summary":{"billed_amount":"0.00","mpfs_benchmark_amount":"0.00"},
                "line_disputes":[
                    {"line_seq":1,"cpt":"99213","billed_amount":"0.00","fmv_facility_amount":"0.00","modifiers":["59"]},
                ],
            }))
            out = root/"bundle"
            env = os.environ.copy(); env["PYTHONPATH"]=str(SRC_DIR); env["SEED"]=SEED_HEX
            r = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"emit_dispute_packet.py"), str(report),
                                "--bundle-dir", str(out), "--patient-id","p","--claim-id","c",
                                "--sign-manifest-env","SEED","--signing-key-id","k1"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            # validate packet
            lines = (out/"dispute_packet.jsonl").read_text().splitlines()
            vr = validate_jsonl_lines(lines)
            self.assertTrue(vr.ok, vr.errors)
            # manifest verifies
            env2 = os.environ.copy(); env2["PYTHONPATH"]=str(SRC_DIR)
            r2 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"verify_manifest_signature.py"),
                                 "--manifest", str(out/"MANIFEST.sha256")],
                                capture_output=True, text=True, env=env2)
            self.assertEqual(r2.returncode, 0, r2.stdout+r2.stderr)
            self.assertTrue(json.loads(r2.stdout)["ok"])
            # sidecar not in manifest
            self.assertNotIn("ed25519", (out/"MANIFEST.sha256").read_text())


if __name__ == "__main__":
    unittest.main()
