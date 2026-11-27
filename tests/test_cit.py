import pytest
from pathlib import Path
import keystone_cit as cit

def test_audit_detects_orphans_and_deadwood(tmp_path):
    # Setup
    ledger = tmp_path / "CITATIONS.md"
    ledger.write_text("[CIT-1] OK\n[CIT-2] DEAD")
    
    doc = tmp_path / "doc.md"
    doc.write_text("Check [CIT-1] and orphan [CIT-3]")
    
    # We mock the args object
    class Args: path = tmp_path
    
    # Use a custom exception or check the logic directly 
    # to avoid sys.exit during tests
    all_found, _ = cit.scan_repo_citations(tmp_path)
    ledger_ids = cit.get_ledger_ids(tmp_path)
    
    assert "CIT-3" in (all_found - ledger_ids)
    assert "CIT-2" in (ledger_ids - all_found)

def test_seed_generates_ledger(tmp_path):
    doc = tmp_path / "doc.md"
    doc.write_text("Use [CIT-100] and [CIT-200]")
    
    class Args: path = tmp_path
    cit.run_seed(Args())
    
    ledger = tmp_path / "CITATIONS.md"
    content = ledger.read_text()
    assert "[CIT-100]" in content
    assert "[CIT-200]" in content

def test_placeholders_ignored(tmp_path):
    ledger = tmp_path / "CITATIONS.md"
    ledger.write_text("")
    
    doc = tmp_path / "doc.md"
    doc.write_text("[VERIFY] this [Date] and [Amount]")
    
    all_found, _ = cit.scan_repo_citations(tmp_path)
    assert len(all_found) == 0
