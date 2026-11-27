import importlib.util
from pathlib import Path


def load_cit_module():
    script_path = Path(__file__).resolve().parent.parent / "keystone-cit.py"
    spec = importlib.util.spec_from_file_location("keystone_cit", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_audit_detects_orphans_and_deadwood(tmp_path: Path):
    cit = load_cit_module()
    ledger = tmp_path / "CITATIONS.md"
    ledger.write_text("[CIT-1] OK\n[CIT-2] DEAD\n", encoding="utf-8")

    doc = tmp_path / "doc.md"
    doc.write_text("Check [CIT-1] and orphan [CIT-3]\n", encoding="utf-8")

    all_found, _ = cit.scan_repo_citations(tmp_path)
    ledger_ids = cit.get_ledger_ids(tmp_path)

    assert "CIT-3" in (all_found - ledger_ids)
    assert "CIT-2" in (ledger_ids - all_found)


def test_seed_generates_ledger(tmp_path: Path):
    cit = load_cit_module()
    doc = tmp_path / "doc.md"
    doc.write_text("Use [CIT-100] and [CIT-200]\n", encoding="utf-8")

    class Args:
        path = tmp_path

    cit.run_seed(Args())

    ledger = tmp_path / "CITATIONS.md"
    content = ledger.read_text(encoding="utf-8")
    assert "CIT-100" in content
    assert "CIT-200" in content


def test_placeholders_ignored(tmp_path: Path):
    cit = load_cit_module()
    ledger = tmp_path / "CITATIONS.md"
    ledger.write_text("", encoding="utf-8")

    doc = tmp_path / "doc.md"
    doc.write_text("[VERIFY] this [Date] and [Amount]\n", encoding="utf-8")

    all_found, _ = cit.scan_repo_citations(tmp_path)
    assert len(all_found) == 0
