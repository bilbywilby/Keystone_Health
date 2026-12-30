import json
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

from med_audit.dispute_packet import evaluate_line_ncci_bundles  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class DriftLedgerHardeningTests(unittest.TestCase):
    def test_gfe_drift_summary_in_emit_gfe_835_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gfe = root / "gfe.csv"
            clm = root / "claim.csv"
            # simple CSVs compatible with adapters
            gfe.write_text("provider_npi,code,units,expected_amount\n1234567890,99213,1,100.00\n")
            clm.write_text("provider_npi,code,units,billed_amount\n1234567890,99213,1,150.00\n")
            out = root / "bundle"
            env = os.environ.copy(); env["PYTHONPATH"] = str(SRC_DIR)
            # emit using gfe+claim csv via gfe_drift? No, emit uses --gfe-csv and --835-file.
            # Use report-json mode for drift propagation: compile_from_audit_report reads gfe_drift_summary.
            report = root / "r.json"
            report.write_text(json.dumps({
                "case_id":"C1","date_of_service":"2026-01-01","cpt_code":"99213",
                "financial_summary":{"billed_amount":"150.00","mpfs_benchmark_amount":"100.00"},
                "gfe_drift_summary":{"line_count":1,"over_gfe_count":1,"unestimated_count":0,"unbilled_count":0,"total_delta_cents":5000}
            }))
            r = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"emit_dispute_packet.py"), str(report),
                                "--bundle-dir", str(out), "--patient-id","p","--claim-id","c"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            header = json.loads((out/"dispute_packet.jsonl").read_text().splitlines()[0])
            self.assertEqual(header["gfe_drift_summary"]["total_delta_cents"], 5000)
            cover = (out/"cover_letter.md").read_text()
            self.assertIn("GFE Drift Summary", cover)
            self.assertIn("Total delta cents: 5000", cover)

    def test_escalation_ledger_cli_append_verify_consolidate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = root / "esc.jsonl"
            env = os.environ.copy(); env["PYTHONPATH"] = str(SRC_DIR)
            r = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"escalation_ledger.py"), "append",
                                "--ledger", str(ledger), "--encounter-id","E1","--rating-area","RA8",
                                "--state","AUDITED","--disputed-cents","5000","--timestamp-utc","2026-01-01T00:00:00Z"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            r2 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"escalation_ledger.py"), "verify",
                                 "--ledger", str(ledger)], capture_output=True, text=True, env=env)
            self.assertEqual(r2.returncode, 0, r2.stdout+r2.stderr)
            v = json.loads(r2.stdout)
            self.assertTrue(v["ok"])
            self.assertEqual(v["entry_count"], 1)
            bills = root/"bills.json"
            bills.write_text(json.dumps([{"encounter_id":"E1","rating_area":"RA8","disputed_cents":5000}]))
            r3 = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"escalation_ledger.py"), "consolidate",
                                 "--bills-json", str(bills)], capture_output=True, text=True, env=env)
            self.assertEqual(r3.returncode, 0, r3.stdout+r3.stderr)
            c = json.loads(r3.stdout)
            self.assertEqual(c["consolidated_disputed_cents"], 5000)

    def test_ncci_unreadable_db_and_missing_dos(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bad = root / "bad.sqlite"
            bad.write_text("not a sqlite db")
            lines = [{"cpt_code":"45380","modifiers":[],"dos":"2026-11-15"}, {"cpt_code":"45378","modifiers":[],"dos":"2026-11-15"}]
            out_lines, summary = evaluate_line_ncci_bundles(lines, bad)
            self.assertTrue(summary.get("db_unreadable"))
            self.assertEqual(summary["bundled_pair_count"], 0)
            # missing DOS
            # use a real db? easier build one
            import zipfile
            from med_audit.ncci_ptp_index import ingest_ncci_zip
            z = root/"z.zip"
            with zipfile.ZipFile(z,"w") as zf:
                zf.writestr("f.txt","Col1\tCol2\tEffective\tDeletion\tModifier\tModInd\n45380\t45378\t20260101\t99991231\t0\t0\n")
            db = root/"ncci.sqlite"
            ingest_ncci_zip(z, db, setting="practitioner", version="v1")
            lines2 = [{"cpt_code":"45380","modifiers":[]}, {"cpt_code":"45378","modifiers":[],"dos":"2026-11-15"}]
            out2, s2 = evaluate_line_ncci_bundles(lines2, db)
            self.assertEqual(s2["dos_missing_line_count"], 1)
            self.assertEqual(s2["bundled_pair_count"], 0)


if __name__ == "__main__":
    unittest.main()
