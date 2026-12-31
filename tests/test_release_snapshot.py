import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseSnapshotTests(unittest.TestCase):
    def test_release_commit_is_in_main_history(self):
        result = subprocess.run(["git", "merge-base", "--is-ancestor", "1777c73", "main"], cwd=ROOT)
        self.assertEqual(0, result.returncode)

    def test_manifest_contains_release_gate(self):
        manifest = (ROOT / "MANIFEST.sha256").read_text(encoding="utf-8")
        self.assertIn("scripts/release_gate.sh", manifest)

    def test_direct_bill_catalog_has_one_entry(self):
        catalog = (ROOT / "keystone-health-ui" / "ui" / "audit" / "AddOnCatalogScreen.kt").read_text(encoding="utf-8")
        self.assertEqual(1, catalog.count('AddOnCatalogEntry("Direct Hospital Bill Review"'))


if __name__ == "__main__":
    unittest.main()
