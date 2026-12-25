"""Manifest hygiene and stdlib purity for the Chaquopy-targeted src/ tree.

* Every src/*.py passes the crypto_boundary AST gate with the package itself
  and Chaquopy's ``java`` platform module allowed.
* Only two modules may import a third-party package, and only the documented
  ones (openpyxl, pydantic); ``cryptography`` is rejected everywhere.
* MANIFEST.sha256 is sorted in LC_ALL=C order, lists existing regular files,
  and leaks no __pycache__/.pyc paths.
"""

import re
import unittest
from pathlib import Path

from src.crypto_boundary import audit_python_file

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
MANIFEST = REPO_ROOT / "MANIFEST.sha256"

# Modules that may import one documented third-party package.
EXTERNAL_ALLOWED = {
    "claims_registry_exporter.py": {"openpyxl"},
    "or_engine.py": {"pydantic"},
}


class StdlibPurityTests(unittest.TestCase):
    def test_src_modules_are_stdlib_only_or_documented(self):
        modules = sorted(SRC_DIR.glob("*.py"))
        self.assertGreater(len(modules), 0)
        for module in modules:
            violations = audit_python_file(module, allowed_modules=("java", "src"))
            allowed = EXTERNAL_ALLOWED.get(module.name, set())
            remaining = [
                violation
                for violation in violations
                if not any(name in violation for name in allowed)
            ]
            self.assertEqual([], remaining, f"{module}: {remaining}")

    def test_cryptography_is_never_imported(self):
        for module in sorted(SRC_DIR.glob("*.py")):
            violations = audit_python_file(module, allowed_modules=("java", "src"))
            self.assertFalse(
                any("cryptography" in violation for violation in violations),
                f"{module} imports cryptography",
            )


class ManifestHygieneTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(MANIFEST.is_file(), f"missing {MANIFEST}")
        self.raw_lines = MANIFEST.read_text(encoding="utf-8").splitlines()

    def test_entries_are_well_formed(self):
        pattern = re.compile(r"^([0-9a-f]{64})  (.+)$")
        for index, line in enumerate(self.raw_lines, start=1):
            match = pattern.match(line)
            self.assertIsNotNone(match, f"line {index} malformed: {line[:80]}")
            self.assertNotIn("\r", line)

    def test_entries_are_sorted_in_c_order(self):
        paths = [line[66:] for line in self.raw_lines]
        expected = sorted(paths, key=lambda path: path.encode("utf-8", "surrogateescape"))
        self.assertEqual(expected, paths)

    def test_no_bytecode_or_cache_paths(self):
        for line in self.raw_lines:
            path = line[66:]
            self.assertNotIn("__pycache__", path)
            self.assertFalse(path.endswith(".pyc"), path)

    def test_listed_files_exist(self):
        missing = [line[66:] for line in self.raw_lines if not (REPO_ROOT / line[66:]).is_file()]
        self.assertEqual([], missing[:10], f"{len(missing)} manifest entries missing on disk")


if __name__ == "__main__":
    unittest.main()
