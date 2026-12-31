from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "RESILIENCE_CONTRACT.md"

DOCUMENTED_RULE_IDS = (
    "Reference Data Integrity",
    "Identifier Validation",
    "Export Manifest Integrity",
    "Manifest & Release Gate",
    "Compose & TalkBack Contract",
    "Robolectric CI Contract",
    "Failure Behavior",
)

EXECUTABLE_TEST_IDS = (
    "test_reference_fixture_contract_passes",
    "test_rating_area_fixture_contains_67_unique_counties",
    "npiValidation_acceptsValidLuhn80840Numbers",
    "npiValidation_rejectsInvalidChecksumsAndPrefixes",
    "parseManifest_reportsAllRejectedRowReasons",
    "parseManifest_rejectsDuplicateConflictingDigests",
    "centsAggregation_rejectsOverflowAndAcceptsMax",
    "android-robolectric.yml",
)


class ResilienceContractDriftTests(unittest.TestCase):
    def test_documented_sections_map_to_executable_contracts(self):
        text = DOC.read_text(encoding="utf-8")
        for rule in DOCUMENTED_RULE_IDS:
            self.assertIn(rule, text, f"Documented rule missing: {rule}")

        python_files = list((ROOT / "tests").rglob("*.py"))
        kotlin_files = list((ROOT / "keystone-health-ui" / "ui-tests" / "jvm").rglob("*.kt"))
        executable_text = "\n".join(
            path.read_text(encoding="utf-8", errors="ignore")
            for path in python_files + kotlin_files
        )

        for test_id in EXECUTABLE_TEST_IDS:
            if test_id.endswith(".yml"):
                self.assertTrue((ROOT / ".github" / "workflows" / test_id).is_file())
            else:
                self.assertIn(test_id, executable_text, f"Executable test ID missing: {test_id}")


if __name__ == "__main__":
    unittest.main()
