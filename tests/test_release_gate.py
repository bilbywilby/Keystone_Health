import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseGateTests(unittest.TestCase):
    def test_release_gate_covers_all_integrity_layers(self):
        script = (ROOT / "scripts" / "release_gate.sh").read_text(encoding="utf-8")
        for required in (
            "reference_integrity_check.py",
            "pytest tests/",
            "pa_audit/tests/test_audit.py",
            "sort -c -k2 MANIFEST.sha256",
            "verify_manifest.py",
            "verify_offline_bundle.py",
        ):
            self.assertIn(required, script)


if __name__ == "__main__":
    unittest.main()
