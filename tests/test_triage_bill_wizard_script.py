import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TriageBillWizardScriptTest(unittest.TestCase):
    def test_triage_script_passes(self):
        proc = subprocess.run(
            ["sh", str(ROOT / "scripts/triage_bill_wizard_models.sh"), str(ROOT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out)
        self.assertIn("OK: API symbols present", out)
        self.assertIn("OK: MANIFEST.sha256 unchanged", out)


if __name__ == "__main__":
    unittest.main()
