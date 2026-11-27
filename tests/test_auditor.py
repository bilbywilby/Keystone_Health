from pathlib import Path
import importlib.util

def load_auditor_module():
    auditor_path = Path(__file__).resolve().parent.parent / "auditor.py"
    spec = importlib.util.spec_from_file_location("auditor", auditor_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_auditor_module_loads():
    mod = load_auditor_module()
    assert mod is not None

def test_audit_detects_orphans_and_deadwood(tmp_path: Path, capsys):
    mod = load_auditor_module()
    # Create a ledger with two entries
    (tmp_path / mod.LEDGER_FILENAME).write_text(
        "- CIT-0001: Used\n- CIT-0002: Unused\n", encoding="utf-8"
    )
    # Create a markdown file that uses one valid and one missing citation
    (tmp_path / "doc.md").write_text(
        "Valid [CIT-0001] and missing [CIT-0999].\n", encoding="utf-8"
    )
    # Run the audit (default pattern)
    mod.audit_directory(str(tmp_path))
    out = capsys.readouterr().out
    assert "Ledger entries:    2" in out
    assert "Unique citations:  2" in out
    assert "CIT-0999" in out      # orphan
    assert "CIT-0002" in out      # deadwood
