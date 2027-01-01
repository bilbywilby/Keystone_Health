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
    import sys

    path = AUDIT_REPO / rel
    audit_src = str(AUDIT_REPO / "src")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    inserted = audit_src not in sys.path
    if inserted:
        sys.path.insert(0, audit_src)
    prev_schema = sys.modules.get("schema")
    if rel != "src/schema.py" and prev_schema is not None:
        # Ensure keystone-audit/src/audit_engine.py resolves keystone-audit/src/schema.py
        schema_file = str(getattr(prev_schema, "__file__", ""))
        if str(AUDIT_REPO / "src") not in schema_file:
            sys.modules.pop("schema", None)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(name, None)
        raise
    finally:
        if prev_schema is not None and "schema" not in sys.modules:
            sys.modules["schema"] = prev_schema
        if inserted and audit_src in sys.path:
            sys.path.remove(audit_src)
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
