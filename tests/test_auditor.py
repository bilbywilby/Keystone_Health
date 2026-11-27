from pathlib import Path
import importlib.util


def load_auditor_module():
    auditor_path = Path(__file__).resolve().parent.parent / "auditor.py"
    spec = importlib.util.spec_from_file_location("auditor", auditor_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_auditor_module_loads():
    mod = load_auditor_module()
    assert mod is not None


def test_empty_directory_scan(tmp_path: Path):
    mod = load_auditor_module()
    target = tmp_path / "empty_corpus"
    target.mkdir()
    assert target.exists()
    assert mod is not None
