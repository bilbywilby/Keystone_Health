import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_compat_aliases.py"


def load_module():
    spec = importlib.util.spec_from_file_location("audit_compat_aliases", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class CompatAliasAuditTests(unittest.TestCase):
    def test_scan_is_scoped_to_denial_decoder_paths(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            denial = root / "DenialDecoderUiState.kt"
            denial.write_text("val activeTab: DecoderTab = DecoderTab.MEANING\n", encoding="utf-8")
            unrelated = root / "Unrelated.kt"
            unrelated.write_text("val title: String = \"Unrelated\"\n", encoding="utf-8")

            findings = module.scan_tree(root)
            self.assertEqual(1, len(findings))
            self.assertIn("DenialDecoderUiState.kt", findings[0][0].name)

    def test_read_only_default_does_not_modify_files(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "DenialDecoderUiState.kt"
            original = "val activeTab: DecoderTab = DecoderTab.MEANING\n"
            path.write_text(original, encoding="utf-8")

            findings = module.scan_tree(root)
            self.assertEqual(1, len(findings))
            self.assertEqual(original, path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
