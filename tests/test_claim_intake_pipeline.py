import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class ClaimIntakePipelineTests(unittest.TestCase):
    def test_clean_text_pipeline(self):
        out = Path(self._tmp("pipe_clean"))
        p = subprocess.run([sys.executable, str(ROOT/"scripts/claim_intake_pipeline.py"), str(ROOT/"examples/eob_sample.txt"), "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = json.loads(p.stdout)
        self.assertTrue(d["ok"])
        self.assertTrue((out/"pipeline_report.json").exists())
        self.assertTrue((out/"manifest.json").exists())

    def test_quarantine_exit_2(self):
        out = Path(self._tmp("pipe_bad"))
        p = subprocess.run([sys.executable, str(ROOT/"scripts/claim_intake_pipeline.py"), str(ROOT/"examples/adversarial/claims_malformed.jsonl"), "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)

    def _tmp(self, name):
        import os
        d = Path(os.environ.get("TMPDIR","/tmp"))/"kh_pipe_tests"
        d.mkdir(parents=True, exist_ok=True)
        return str(d/name)

if __name__ == "__main__":
    unittest.main()
