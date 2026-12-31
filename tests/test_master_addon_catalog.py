import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MasterAddonCatalogTests(unittest.TestCase):
    def test_catalog_has_no_duplicate_direct_bill_entry(self):
        catalog = (ROOT / "keystone-health-ui" / "ui" / "audit" / "AddOnCatalogScreen.kt").read_text(encoding="utf-8")
        self.assertEqual(1, catalog.count('AddOnCatalogEntry("Direct Hospital Bill Review"'))

    def test_expressive_vector_has_ten_unique_ids(self):
        payload = json.loads((ROOT / "tests" / "fixtures" / "expressive_m3_vectors.json").read_text(encoding="utf-8"))
        ids = [item["id"] for item in payload["add_ons"]]
        self.assertEqual(10, len(ids))
        self.assertEqual(10, len(set(ids)))

    def test_critical_origin_files_exist(self):
        for rel in (
            "keystone-health-ui/ui/MainActivity.kt",
            "keystone-health-ui/ui/theme/KeystoneTheme.kt",
            "keystone-health-ui/ui/audit/ClaimAuditModels.kt",
            "keystone-health-ui/ui/audit/KeystoneAdaptiveAuditScaffold.kt",
        ):
            self.assertTrue((ROOT / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
