import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "adversarial"


class AdversarialLedgerTests(unittest.TestCase):
    def test_truncated_jsonl_quarantined(self):
        r = subprocess.run([sys.executable, str(ROOT/"scripts/check_adversarial_ledger.py"), "--jsonl", str(FIX/"jsonl_truncated.jsonl")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        obj = json.loads(r.stdout)
        self.assertFalse(obj["ok"])
        self.assertEqual(obj["ingest"]["quarantined_count"], 1)
        self.assertEqual(obj["ingest"]["valid_count"], 1)
        self.assertEqual(obj["ingest"]["quarantined"][0]["code"], "TRUNCATED_JSONL_LINE")

    def test_nul_control_char_quarantined(self):
        r = subprocess.run([sys.executable, str(ROOT/"scripts/check_adversarial_ledger.py"), "--jsonl", str(FIX/"jsonl_nul_mixed.jsonl")], capture_output=True, text=True)
        obj = json.loads(r.stdout)
        codes = [q["code"] for q in obj["ingest"]["quarantined"]]
        self.assertIn("INVALID_CONTROL_CHARS", codes)

    def test_date_order_flagged(self):
        r = subprocess.run([sys.executable, str(ROOT/"scripts/check_adversarial_ledger.py"), "--jsonl", str(FIX/"date_out_of_order.jsonl")], capture_output=True, text=True)
        obj = json.loads(r.stdout)
        codes = [f["code"] for f in obj["findings"]]
        self.assertIn("DOS_AFTER_ADJUDICATION", codes)
        self.assertIn("RA_ROLLOVER_UNVERIFIED", codes)

    def test_ncci_indicator_rules(self):
        r = subprocess.run([sys.executable, str(ROOT/"scripts/check_adversarial_ledger.py"), "--ncci-json", str(FIX/"ncci_cases.json")], capture_output=True, text=True)
        obj = json.loads(r.stdout)
        codes = {f["claim_id"]: f["code"] for f in obj["findings"]}
        self.assertEqual(codes["ADV-NCCI-01"], "UNBUNDLED_PTP_NON_OVERRIDABLE")
        self.assertEqual(codes["ADV-NCCI-02"], "UNVERIFIED_CONTRACT_TERM")
        self.assertEqual(codes["ADV-NCCI-03"], "NCCI_CCMI_9_DELETED")

    def test_nsa_flags(self):
        r = subprocess.run([sys.executable, str(ROOT/"scripts/check_adversarial_ledger.py"), "--jsonl", str(FIX/"nsa_cases.jsonl")], capture_output=True, text=True)
        obj = json.loads(r.stdout)
        codes = [f["code"] for f in obj["findings"]]
        self.assertIn("NSA_EMERGENCY_BALANCE_BILL_FLAG", codes)
        self.assertIn("NSA_CONSENT_UNVERIFIED", codes)
        self.assertIn("NSA_POST_STAB_CONSENT_UNVERIFIED", codes)


if __name__ == "__main__":
    unittest.main()
