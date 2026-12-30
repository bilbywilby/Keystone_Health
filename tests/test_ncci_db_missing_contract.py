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

from med_audit.dispute_packet import compile_from_audit_report  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class NcciDbMissingContractTests(unittest.TestCase):
    def test_missing_db_path_is_reported_deterministically(self) -> None:
        report = {"case_id": "C1", "date_of_service": "2026-11-15", "cpt_code": "99213",
                  "financial_summary": {"billed_amount": "100.00", "mpfs_benchmark_amount": "80.00"}}
        recs = compile_from_audit_report(
            report, created_utc="2026-01-01T00:00:00Z", salt=b"s", patient_id="p", claim_id="c",
            ncci_db_path="/no/such/ncci.sqlite",
        )
        vr = validate_jsonl_lines([json.dumps(r) for r in recs])
        self.assertTrue(vr.ok, vr.errors)
        s = recs[0]["ncci_summary"]
        self.assertEqual(s["enabled"], True)
        self.assertEqual(s.get("db_missing"), True)
        self.assertEqual(s["bundled_pair_count"], 0)

    def test_emit_cli_missing_db_path_still_emits_valid_packet(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            report = d / "r.json"
            report.write_text(json.dumps({
                "case_id": "C1", "date_of_service": "2026-11-15", "cpt_code": "99213",
                "financial_summary": {"billed_amount": "100.00", "mpfs_benchmark_amount": "80.00"}
            }))
            out = d / "p.jsonl"
            env = os.environ.copy(); env["PYTHONPATH"] = str(SRC_DIR)
            r = subprocess.run([sys.executable, str(ROOT_DIR/"scripts"/"emit_dispute_packet.py"), str(report),
                                "--out", str(out), "--ncci-db", str(d/"missing.sqlite"), "--patient-id","p","--claim-id","c"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            recs = [json.loads(l) for l in out.read_text().splitlines() if l.strip()]
            self.assertTrue(recs[0]["ncci_summary"]["db_missing"])


if __name__ == "__main__":
    unittest.main()
