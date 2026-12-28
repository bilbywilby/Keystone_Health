import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PracticeScenariosTest(unittest.TestCase):
    def test_scenarios_validate(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/check_scenarios.py"), str(ROOT / "examples/scenarios")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out)
        self.assertIn("SCENARIOS OK (3)", out)

    def test_scenarios_have_expected_real_world_flags(self):
        scenarios = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "examples/scenarios").glob("*.json")}
        self.assertIn("oon_er_surprise_bill.json", scenarios)
        self.assertIn("nonprofit_501r_eca_moratorium.json", scenarios)
        self.assertIn("pa_outpatient_coinsurance_cap.json", scenarios)
        self.assertIn("NSA_PROTECTION_CANDIDATE", scenarios["oon_er_surprise_bill.json"]["expected_flags"])
        self.assertIn("501R_ECA_MORATORIUM_REVIEW", scenarios["nonprofit_501r_eca_moratorium.json"]["expected_flags"])
        self.assertTrue(scenarios["pa_outpatient_coinsurance_cap.json"]["synthetic"])


if __name__ == "__main__":
    unittest.main()
