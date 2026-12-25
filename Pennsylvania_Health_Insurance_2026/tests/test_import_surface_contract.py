"""Import-surface contract for the Keystone audit plugin system.

Zero-dependency (unittest + stdlib). Catches circular imports, missing
re-exports and entry-point drift without an Android runtime.
"""

from __future__ import annotations

import ast
import importlib
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"

CANONICAL_EXPORTS = {
    "src.plugin_loader": (
        "ConfigValidationError",
        "DEFAULT_RULE_CLASS_MAP",
        "ExtendedSolRule",
        "Registry",
        "YAMLPluginLoader",
    ),
    "src.sol_rule": ("ExtendedSolRule", "StatuteOfLimitationsRule"),
    "src.engine": ("ConfigValidationError",),
}

AUDIT_ENTRY_POINT_GROUP = "keystone.audit.rules"


def _top_level_disallowed_imports(path: Path) -> list[str]:
    """Only module-level imports: a module must import cleanly without PyYAML."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    permitted = set(sys.stdlib_module_names) | {"java", "src"}
    bad: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in permitted:
                    bad.append(f"{path.name}:{node.lineno} import {alias.name}")
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            top = node.module.split(".")[0]
            if top not in permitted:
                bad.append(f"{path.name}:{node.lineno} from {node.module}")
    return bad


def _function_level_imports(path: Path, module_name: str) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[str] = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] == module_name:
                        found.append(fn.name)
    return found


class ImportSurfaceTests(unittest.TestCase):
    def test_public_symbols_resolve_from_canonical_modules(self) -> None:
        for module_name, symbols in CANONICAL_EXPORTS.items():
            module = importlib.import_module(module_name)
            for symbol in symbols:
                self.assertTrue(
                    hasattr(module, symbol),
                    f"{module_name} is missing public symbol {symbol}",
                )

    def test_reexports_keep_object_identity(self) -> None:
        loader = importlib.import_module("src.plugin_loader")
        sol = importlib.import_module("src.sol_rule")
        engine = importlib.import_module("src.engine")
        self.assertIs(loader.ExtendedSolRule, sol.ExtendedSolRule)
        self.assertIs(loader.ConfigValidationError, engine.ConfigValidationError)

    def test_plugin_loader_all_matches_the_documented_exports(self) -> None:
        loader = importlib.import_module("src.plugin_loader")
        self.assertEqual(set(CANONICAL_EXPORTS["src.plugin_loader"]), set(loader.__all__))

    def test_required_attributes_and_methods(self) -> None:
        from src.plugin_loader import ExtendedSolRule, Registry, YAMLPluginLoader

        for method in ("load_from_dict", "load_from_file", "load_from_yaml_path"):
            self.assertTrue(callable(getattr(YAMLPluginLoader, method)), method)
        for method in ("register", "get", "values"):
            self.assertTrue(callable(getattr(Registry, method)), method)

        rule = ExtendedSolRule()
        self.assertTrue(callable(getattr(rule, "evaluate")))
        self.assertTrue(callable(getattr(rule, "validate_invariants")))
        self.assertEqual("PA_SOL_CHECK", rule.rule_id)
        self.assertTrue(rule.statute_citation.startswith("42 Pa.C.S."))
        self.assertEqual(4, rule.sol_years)

    def test_fresh_interpreter_imports_the_loader_first(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-c", "import src.plugin_loader; print('ok')"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("ok", proc.stdout)

    def test_entry_point_discovery_is_empty_and_does_not_raise(self) -> None:
        from importlib.metadata import entry_points

        eps = entry_points()
        if hasattr(eps, "select"):
            matches = list(eps.select(group=AUDIT_ENTRY_POINT_GROUP))
        else:  # pragma: no cover - Python < 3.10
            matches = list(eps.get(AUDIT_ENTRY_POINT_GROUP, []))
        self.assertEqual([], matches)

    def test_explicit_module_path_fallback_resolves(self) -> None:
        module = importlib.import_module("src.plugin_loader")
        self.assertTrue(hasattr(module, "YAMLPluginLoader"))

    def test_loader_modules_are_stdlib_pure(self) -> None:
        for name in ("plugin_loader.py", "sol_rule.py"):
            path = SRC_DIR / name
            self.assertTrue(path.is_file(), path)
            self.assertEqual([], _top_level_disallowed_imports(path), name)

    def test_pyyaml_is_only_imported_lazily(self) -> None:
        path = SRC_DIR / "plugin_loader.py"
        self.assertEqual([], [
            line for line in _top_level_disallowed_imports(path) if "yaml" in line
        ])
        self.assertIn("_parse_config_text", _function_level_imports(path, "yaml"))


if __name__ == "__main__":
    unittest.main()
