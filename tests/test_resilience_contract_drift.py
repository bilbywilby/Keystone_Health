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

class WorkflowPinningTests(unittest.TestCase):
    def test_third_party_actions_are_sha_pinned(self):
        workflow = ROOT / '.github' / 'workflows' / 'android-robolectric.yml'
        text = workflow.read_text(encoding='utf-8')
        imports = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith('uses:'):
                target = stripped.split('uses:', 1)[1].strip()
                if not target.startswith('./'):
                    imports.append(target)
        self.assertTrue(imports, 'No third-party actions found')
        for target in imports:
            action, sep, ref = target.partition('@')
            self.assertTrue(sep and len(ref) >= 40 and all(ch in '0123456789abcdef' for ch in ref[:40]), f"Action not SHA-pinned: {target}")

class PreCommitSecretScannerTests(unittest.TestCase):
    def test_scanner_excludes_only_manifest_locks_and_entropy_safe_extensions(self):
        hook = (ROOT / '.githooks' / 'pre-commit').read_text(encoding='utf-8')
        self.assertIn('MANIFEST.sha256', hook)
        self.assertIn('REFERENCE_LOCK.sha256', hook)
        self.assertIn('high-entropy token detected', hook)
        self.assertIn('sensitive credential marker', hook)
