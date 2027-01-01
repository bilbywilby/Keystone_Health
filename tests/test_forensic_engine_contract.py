import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT_REPO = (
    ROOT / "keystone-audit"
    if (ROOT / "keystone-audit").is_dir()
    else ROOT.parent / "projects" / "keystone-audit"
)


def load_module(name: str, rel: str):
    path = AUDIT_REPO / rel
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    import sys
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(name, None)
        raise
    return module


class ForensicEngineContractTests(unittest.TestCase):
    def test_schema_and_engine_are_available(self):
        schema = load_module("keystone_schema_contract", "src/schema.py")
        engine = load_module("keystone_audit_engine_contract", "src/audit_engine.py")
        self.assertTrue(hasattr(schema, "SCHEMA_VERSION"))
        self.assertTrue(hasattr(engine, "AuditEngine"))
        self.assertTrue(hasattr(engine, "rule_statute_of_limitations"))
        self.assertTrue(hasattr(engine, "rule_no_surprises_act"))

    def test_schema_version_is_stable(self):
        schema = load_module("keystone_schema_version_contract", "src/schema.py")
        self.assertRegex(schema.SCHEMA_VERSION, r"^1\.[0-9]+$")


if __name__ == "__main__":
    unittest.main()
