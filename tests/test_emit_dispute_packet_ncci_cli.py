from __future__ import annotations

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

from med_audit.ncci_ptp_index import ingest_ncci_zip  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


class EmitDisputePacketNcciCliTests(unittest.TestCase):
    def test_cli_ncci_flags_emit_bundled_and_bypassed_lines(self) -> None:
        script = ROOT_DIR / "scripts" / "emit_dispute_packet.py"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zpath = root / "ccipra_v330r0.zip"
            dbpath = root / "ncci.sqlite"
            report_path = root / "report.json"
            out_path = root / "packet.jsonl"

            tsv = (
                "Col1\tCol2\tEffective\tDeletion\tModifier\tModInd\n"
                "45380\t45378\t20260101\t99991231\t1\t1\n"
                "11104\t11102\t20260101\t99991231\t0\t0\n"
            )
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("ccipra_v330r0.txt", tsv)
            ingest_ncci_zip(zpath, dbpath, setting="practitioner", version="v330r0")

            report = {
                "case_id": "CASE-NCCI-1",
                "date_of_service": "2026-11-15",
                "cpt_code": "45380",
                "financial_summary": {"billed_amount": "1000.00", "mpfs_benchmark_amount": "800.00"},
                "line_disputes": [
                    {"line_seq": 1, "cpt": "45380", "billed_amount": "500.00", "fmv_facility_amount": "400.00", "modifiers": ["XS"]},
                    {"line_seq": 2, "cpt": "45378", "billed_amount": "300.00", "fmv_facility_amount": "250.00", "modifiers": []},
                    {"line_seq": 3, "cpt": "11104", "billed_amount": "200.00", "fmv_facility_amount": "150.00", "modifiers": ["59"]},
                    {"line_seq": 4, "cpt": "11102", "billed_amount": "100.00", "fmv_facility_amount": "80.00", "modifiers": []},
                ],
            }
            report_path.write_text(json.dumps(report), encoding="utf-8")

            env = dict(os.environ)
            env["PYTHONPATH"] = str(SRC_DIR)
            proc = subprocess.run(
                [sys.executable, str(script), str(report_path),
                 "--ncci-db", str(dbpath), "--ncci-setting", "practitioner",
                 "--service-date", "2026-11-15", "--out", str(out_path),
                 "--patient-id", "P1", "--claim-id", "C1"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)

            lines = out_path.read_text(encoding="utf-8").splitlines()
            vr = validate_jsonl_lines(lines)
            self.assertTrue(vr.ok, vr.errors)
            recs = [json.loads(l) for l in lines if l.strip()]
            header = recs[0]
            summary = header.get("ncci_summary", {})
            self.assertEqual(summary.get("bundled_pair_count"), 2)
            self.assertEqual(summary.get("bypassed_pair_count"), 1)
            self.assertEqual(summary.get("unresolved_bundled_count"), 1)

            by_cpt = {r["cpt"]: r for r in recs if r.get("record_type") == "line_dispute"}
            self.assertTrue(any(f.get("status") == "BYPASSED_BY_MODIFIER" for f in by_cpt["45380"].get("ncci", {}).get("ptp_flags", [])))
            self.assertTrue(any(f.get("status") == "BUNDLED_UNRESOLVED" for f in by_cpt["11104"].get("ncci", {}).get("ptp_flags", [])))


if __name__ == "__main__":
    unittest.main()
