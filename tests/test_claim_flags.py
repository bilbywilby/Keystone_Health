import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.claim_flags import flag_claim_amounts  # noqa: E402

SCRIPT = ROOT / "scripts" / "check_claim_flags.py"


class TestClaimFlags(unittest.TestCase):
    def test_high_out_of_pocket_pct(self):
        flags = flag_claim_amounts(billed_cents=10000, allowed_cents=8000, paid_cents=4000, patient_resp_cents=6000)
        codes = {f.code for f in flags}
        self.assertIn("HIGH_OUT_OF_POCKET_PCT", codes)

    def test_payer_reduced(self):
        flags = flag_claim_amounts(billed_cents=10000, allowed_cents=8000, paid_cents=5000, patient_resp_cents=1000)
        codes = {f.code for f in flags}
        self.assertIn("PAYER_REDUCED", codes)

    def test_low_allowed_ratio(self):
        flags = flag_claim_amounts(billed_cents=10000, allowed_cents=3000, paid_cents=3000, patient_resp_cents=0)
        codes = {f.code for f in flags}
        self.assertIn("LOW_ALLOWED_RATIO", codes)

    def test_no_flags_when_normal(self):
        flags = flag_claim_amounts(billed_cents=10000, allowed_cents=8000, paid_cents=8000, patient_resp_cents=0)
        self.assertEqual(flags, [])

    def test_zero_billed_is_fail_closed_for_ratio(self):
        flags = flag_claim_amounts(billed_cents=0, allowed_cents=100, paid_cents=0, patient_resp_cents=50)
        codes = {f.code for f in flags}
        self.assertIn("OUT_OF_POCKET_UNVERIFIABLE", codes)
        self.assertIn("LOW_ALLOWED_RATIO_UNVERIFIABLE", codes)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            flag_claim_amounts(billed_cents=-1, allowed_cents=0, paid_cents=0, patient_resp_cents=0)

    def test_cli_flags_exit_2(self):
        inp = json.dumps({"billed_cents": 10000, "allowed_cents": 3000, "paid_cents": 2000, "patient_resp_cents": 1000})
        r = subprocess.run([sys.executable, str(SCRIPT)], input=inp, text=True, capture_output=True)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertFalse(obj["ok"])
        self.assertIn("LOW_ALLOWED_RATIO", obj["codes"])

    def test_cli_ok_exit_0(self):
        inp = json.dumps({"billed_cents": 10000, "allowed_cents": 8000, "paid_cents": 8000, "patient_resp_cents": 0})
        r = subprocess.run([sys.executable, str(SCRIPT)], input=inp, text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
