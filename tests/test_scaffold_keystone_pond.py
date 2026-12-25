import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path


def _run(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "scripts/scaffold_keystone_pond.py", "--root", str(root), "--verify", *extra],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )


def test_scaffold_creates_zones_and_manifest(tmp_path: Path) -> None:
    root = tmp_path / "pond"
    env = os.environ.copy()
    env["KEYSTONE_HMAC_SALT"] = "unit-test-salt-0123456789"
    cp = subprocess.run(
        [sys.executable, "scripts/scaffold_keystone_pond.py", "--root", str(root), "--verify"],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert cp.returncode == 0, cp.stderr + cp.stdout
    for name in ["raw", "_quarantine", "curated_ledger", "public_pond", "manifests"]:
        p = root / name
        assert p.is_dir()
        assert stat.S_IMODE(p.stat().st_mode) == 0o700
    manifest = root / "manifests/MANIFEST.sha256"
    assert manifest.is_file()
    assert stat.S_IMODE(manifest.stat().st_mode) == 0o600
    # manifest verifies (script already did, but recheck by running again)
    cp2 = _run(root)
    assert cp2.returncode == 0, cp2.stderr + cp2.stdout


def test_small_cell_suppression_and_quarantine(tmp_path: Path) -> None:
    root = tmp_path / "pond"
    env = os.environ.copy()
    env["KEYSTONE_HMAC_SALT"] = "unit-test-salt-0123456789"
    # create raw input before run
    raw = root / "raw"
    raw.mkdir(parents=True)
    (raw / "claims.jsonl").write_text(
        '{"claim_id":"C1","patient_id":"P1","billed_amount":"120.00","benchmark_amount":"100.00","statute_ref":"NSA"}\n'
        '{bad json}\n',
        encoding="utf-8",
    )
    cp = subprocess.run(
        [sys.executable, "scripts/scaffold_keystone_pond.py", "--root", str(root), "--verify"],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert cp.returncode == 0, cp.stderr + cp.stdout
    summary = json.loads((root / "public_pond/variance_summary.json").read_text())
    assert summary["total_records"] == 1
    assert summary["small_cell_suppressed"] is True
    assert summary["tier_counts"] == {}
    q = (root / "_quarantine/quarantine.jsonl").read_text()
    assert '"reason"' in q
    assert '"line": 2' in q
