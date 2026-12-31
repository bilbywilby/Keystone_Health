import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MasterSourceRecoveryTests(unittest.TestCase):
    def test_critical_origin_files_exist(self):
        required = (
            "keystone-health-ui/ui/MainActivity.kt",
            "keystone-health-ui/ui/theme/KeystoneTheme.kt",
            "keystone-health-ui/ui/audit/ClaimAuditModels.kt",
            "keystone-health-ui/ui/audit/KeystoneAdaptiveAuditScaffold.kt",
            "keystone-health-ui/src/main/kotlin/com/antigem/directbill/DirectBillEngine.kt",
            "keystone-health-ui/ui/m3/directbill/DirectBillReviewScreen.kt",
        )
        for rel in required:
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_direct_bill_engine_remains_exact_cents(self):
        engine = (ROOT / "keystone-health-ui/src/main/kotlin/com/antigem/directbill/DirectBillEngine.kt").read_text(encoding="utf-8")
        self.assertIn("safeAdd", engine)
        self.assertIn("MISSING_BENCHMARK", (ROOT / "keystone-health-ui/src/main/kotlin/com/antigem/directbill/DirectBillModels.kt").read_text(encoding="utf-8") )


if __name__ == "__main__":
    unittest.main()
