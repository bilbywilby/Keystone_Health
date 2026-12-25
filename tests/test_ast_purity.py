import ast
import sys
import unittest
from pathlib import Path

# Update paths to match your exact pipeline modules.
PIPELINE_MODULES = [
    Path("src/carc_rule_layer.py"),
    Path("scripts/manifest_gate.py"),
    Path("scripts/check_import_purity.py"),
]

# Add local package top-level names here so intra-repo imports are not flagged.
ALLOWED_LOCAL_ROOTS = {"src", "scripts", "tests"}


def _collect_imported_roots(file_path: Path) -> set[str]:
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    return roots


class PipelineModulesAstStdlibPurityTestCase(unittest.TestCase):
    def test_pipeline_modules_import_only_stdlib_and_allowed_locals(self) -> None:
        stdlib_roots = set(sys.stdlib_module_names)
        existing_files = [p for p in PIPELINE_MODULES if p.exists()]
        if not existing_files:
            self.skipTest("None of the configured PIPELINE_MODULES exist in current directory")

        for path in existing_files:
            with self.subTest(module=str(path)):
                roots = _collect_imported_roots(path)
                disallowed = {
                    root for root in roots
                    if root not in stdlib_roots and root not in ALLOWED_LOCAL_ROOTS
                }
                self.assertEqual(disallowed, set(), f"{path} imports non-stdlib roots: {sorted(disallowed)}")
