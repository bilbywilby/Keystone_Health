import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"


class EmitDisputePacketEdgeCasesTests(unittest.TestCase):
    def _run(self, gfe_csv: str, edi: str, extra_args=None):
        td = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__('shutil').rmtree(td, ignore_errors=True))
        d = Path(td)
        gfe = d / "gfe.csv"
        gfe.write_text(gfe_csv)
        edi_f = d / "remit.835"
        edi_f.write_text(edi)
        out = d / "out.jsonl"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SRC_DIR)
        cmd = [sys.executable, str(ROOT_DIR / "scripts" / "emit_dispute_packet.py"),
               "--gfe-csv", str(gfe), "--835-file", str(edi_f), "--out", str(out),
               "--rating-area", "RA8", "--service-date", "2026-06-15",
               "--patient-id", "P1", "--claim-id", "C1"]
        if extra_args:
            cmd.extend(extra_args)
        r = subprocess.run(cmd, capture_output=True, text=True, env=env)
        return r, out

    def test_zero_and_negative_variance_rounding(self) -> None:
        # billed 100.005? no - our adapter rounds half up at parse. Use values that produce rounding.
        gfe = "provider_npi,code,units,expected_amount\n1234567890,99213,1,300.00\n1234567890,99214,1,200.00\n"
        # 99213 billed exactly same (zero variance), 99214 billed less (negative variance -> clamped to 0 overcharge)
        edi = (
            "N1*PE*P*XX*1234567890~"
            "CLP*C1*1*0*0~SVC*HC:99213*300.00*300.00**1*L1~"
            "SVC*HC:99214*150.00*150.00**1*L2~"
        )
        r, out = self._run(gfe, edi)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        sys.path.insert(0, str(SRC_DIR))
        from med_audit.dispute_packet_validator import validate_packet_file
        rep = validate_packet_file(out)
        self.assertTrue(rep.ok, rep.errors)
        recs = [json.loads(l) for l in out.read_text().splitlines() if l.strip()]
        lines = [x for x in recs if x.get("record_type") == "line_dispute"]
        self.assertEqual(len(lines), 2)
        by_cpt = {l["cpt"]: l for l in lines}
        self.assertEqual(by_cpt["99213"]["verdict"], "PASS")
        self.assertEqual(by_cpt["99213"]["pricing"]["overcharge_delta"], "0.00")
        self.assertEqual(by_cpt["99214"]["verdict"], "PASS")  # negative variance -> no overcharge
        self.assertEqual(by_cpt["99214"]["pricing"]["overcharge_delta"], "0.00")

    def test_partial_match_unmatched_estimate_still_emits_claim_lines(self) -> None:
        # estimate has 99214 not present in 835; 835 has 99213
        gfe = "provider_npi,code,units,expected_amount\n1234567890,99214,1,200.00\n1234567890,99213,1,100.00\n"
        edi = "N1*PE*P*XX*1234567890~CLP*C1*1*0*0~SVC*HC:99213*150.00*150.00**1*L1~"
        r, out = self._run(gfe, edi)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        recs = [json.loads(l) for l in out.read_text().splitlines() if l.strip()]
        lines = [x for x in recs if x.get("record_type") == "line_dispute"]
        # emits claim lines present in 835
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["cpt"], "99213")
        self.assertEqual(lines[0]["verdict"], "CRITICAL_OVERCHARGE")  # 50% over

    def test_decimal_rounding_half_up(self) -> None:
        # 1/300 overage => 0.33% variance; amounts quantized
        gfe = "provider_npi,code,units,expected_amount\n1234567890,99213,1,300.00\n"
        edi = "N1*PE*P*XX*1234567890~CLP*C1*1*0*0~SVC*HC:99213*301.00*301.00**1*L1~"
        r, out = self._run(gfe, edi)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        recs = [json.loads(l) for l in out.read_text().splitlines() if l.strip()]
        line = [x for x in recs if x.get("record_type") == "line_dispute"][0]
        self.assertEqual(line["pricing"]["billed_amount"], "301.00")
        self.assertEqual(line["pricing"]["overcharge_delta"], "1.00")
        # variance_pct = 0.33
        self.assertEqual(line["pricing"]["variance_pct"], "0.33")
        self.assertEqual(line["verdict"], "POTENTIAL_AUDIT")


if __name__ == "__main__":
    unittest.main()
