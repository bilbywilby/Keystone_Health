import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"


class EmitDisputePacketCliTests(unittest.TestCase):
    def test_emit_from_gfe_and_835(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            gfe = d / "gfe.csv"
            gfe.write_text("provider_npi,code,units,expected_amount\n1234567890,27447,1,1000.00\n")
            edi = d / "remit.835"
            edi.write_text(
                "CLP*CLM77*1*1500.00*900.00*200.00*11*CTRL77~"
                "N1*PE*SURGICAL GRP*XX*1234567890~"
                "SVC*HC:27447:RT*1450.00*700.00**1*L1~"
                "CAS*CO*45*300.00*1~CAS*PR*1*100.00*1~"
            )
            out = d / "out.jsonl"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(SRC_DIR)
            r = subprocess.run(
                [sys.executable, str(ROOT_DIR / "scripts" / "emit_dispute_packet.py"),
                 "--gfe-csv", str(gfe), "--835-file", str(edi), "--out", str(out),
                 "--rating-area", "RA8", "--service-date", "2026-06-15",
                 "--patient-id", "P1", "--claim-id", "CLM77"],
                capture_output=True, text=True, env=env,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            payload = json.loads(r.stdout)
            self.assertTrue(payload["ok"])
            # validate
            sys.path.insert(0, str(SRC_DIR))
            from med_audit.dispute_packet_validator import validate_packet_file
            rep = validate_packet_file(out)
            self.assertTrue(rep.ok, rep.errors)
            recs = [json.loads(l) for l in out.read_text().splitlines() if l.strip()]
            line = recs[1]
            self.assertEqual(line["cas_checklist"]["route"], "APPEAL")
            self.assertEqual(line["cas_checklist"]["group_totals"]["CO"], "300.00")
            self.assertEqual(line["gfe_variance"]["ppdr_eligible"], True)
            self.assertEqual(line["verdict"], "CRITICAL_OVERCHARGE")
            # no raw PII
            blob = out.read_text()
            self.assertNotIn("1234567890", blob)
            self.assertNotIn("SURGICAL GRP", blob)


if __name__ == "__main__":
    unittest.main()
