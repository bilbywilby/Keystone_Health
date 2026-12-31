import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "reference_integrity_check.py"


def load_module():
    spec = importlib.util.spec_from_file_location("reference_integrity_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ReferenceIntegrityTests(unittest.TestCase):
    def test_reference_fixture_contract_passes(self):
        module = load_module()
        self.assertEqual(0, module.main())

    def test_rating_area_fixture_contains_67_unique_counties(self):
        path = ROOT / "data" / "reference" / "pa_rating_areas_and_counties.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        counties = []
        for area in payload["rating_areas"].values():
            counties.extend(area["counties"])
        self.assertEqual(67, len(counties))
        self.assertEqual(67, len(set(counties)))

    def test_shared_validation_vectors_cover_python_bounds(self):
        vector_path = ROOT / "tests" / "fixtures" / "validation_vectors.json"
        vectors = json.loads(vector_path.read_text(encoding="utf-8"))
        self.assertIn("99213", vectors["cpt_hcpcs"]["valid"])
        self.assertIn("1234567893", vectors["npi"]["valid"])
        self.assertIn("42001", vectors["county_fips_pa"]["valid"])
        self.assertIn(9223372036854775807, vectors["cents"]["valid"])
        self.assertIn(-1, vectors["cents"]["invalid"])

    def test_unsafe_manifest_vectors_include_encoded_traversal(self):
        vector_path = ROOT / "tests" / "fixtures" / "validation_vectors.json"
        vectors = json.loads(vector_path.read_text(encoding="utf-8"))
        unsafe = "\n".join(vectors["unsafe_manifest_paths"])
        self.assertIn("%2e%2e%2f", unsafe)
        self.assertIn("..\\", unsafe)
        self.assertIn("\u0000", unsafe)

    def test_missing_required_fixture_is_detected(self):
        # Use a temporary copy of the integrity contract by patching REF,
        # which verifies fail-closed behavior without mutating repository data.
        module = load_module()
        original_ref = module.REF
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                module.REF = Path(temp_dir)
                self.assertEqual(1, module.main())
        finally:
            module.REF = original_ref


if __name__ == "__main__":
    unittest.main()

class ManifestAtomicityTests(unittest.TestCase):
    def test_regenerator_uses_atomic_replace_and_sorted_output(self):
        script = (ROOT / "scripts" / "regen_manifest.py").read_text(encoding="utf-8")
        self.assertIn("tempfile.mkstemp", script)
        self.assertIn("os.replace", script)
        self.assertIn("os.fsync", script)

        manifest = (ROOT / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
        names = [line.split("  ", 1)[1] for line in manifest if "  " in line]
        self.assertEqual(names, sorted(names, key=lambda value: value.encode("utf-8")))
