#!/usr/bin/env python3
"""Check drift between a source repo and a folded snapshot (stdlib-only).

Fail-closed: missing roots/paths or hash mismatches return exit 1.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
MAX_BYTES = 10 * 1024 * 1024
DEFAULT_PATHS = [
    "scripts/triage_bill_wizard_models.sh",
    "scripts/check_scenarios.py",
    "scripts/sanitize_eob.py",
    "examples/README.md",
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_pair(src: Path, folded: Path, rel: str) -> tuple[Path, Path, str, str]:
    # syntax: source_rel=folded_rel (layout-aware mapping)
    if "=" in rel:
        src_rel, folded_rel = rel.split("=", 1)
        return src / src_rel, folded / folded_rel, src_rel, folded_rel
    return src / rel, folded / rel, rel, rel


def _normalize_layout_text(text: str) -> str:
    # Normalize known layout-adapted import/path differences (Health/src <-> src).
    out = []
    for line in text.splitlines():
        s = line.strip()
        # normalize ROOT resolution
        if s.startswith('ROOT = Path(__file__).resolve().parents['):
            out.append('@@ROOT@@')
            continue
        # normalize sys.path layout lines
        if s.startswith('sys.path.insert(0, str(ROOT / "Health"))'):
            continue
        if s.startswith('sys.path.insert(0, str(ROOT / "Health" / "src"))'):
            out.append('@@SYS_PATH_SRC@@')
            continue
        if s == 'sys.path.insert(0, str(ROOT))':
            continue
        if s.startswith('sys.path.insert(0, str(ROOT / "src"))'):
            out.append('@@SYS_PATH_SRC@@')
            continue
        # normalize doc path mentions
        line = line.replace('Health/src/cob_reconcile.py', 'src/cob_reconcile.py')
        line = line.replace('Health/src/cob_fixtures.py', 'src/cob_fixtures.py')
        line = line.replace('Health/src/cob_ledger.py', 'src/cob_ledger.py')
        line = line.replace('Health/tests/test_cob_reconciliation.py', 'tests/test_cob_reconciliation.py')
        line = line.replace('Health/tests/test_cob_reconciliation_adversarial.py', 'tests/test_cob_reconciliation_adversarial.py')
        line = line.replace('Health/tests/test_cob_ledger.py', 'tests/test_cob_ledger.py')
        line = line.replace('Health/tests/test_cob_order_invariance.py', 'tests/test_cob_order_invariance.py')
        line = line.replace('src/cob_reconcile.py (or Health/src/cob_reconcile.py)', 'src/cob_reconcile.py')
        line = line.replace('src/cob_fixtures.py (or Health/src/cob_fixtures.py)', 'src/cob_fixtures.py')
        line = line.replace('src/cob_ledger.py (or Health/src/cob_ledger.py)', 'src/cob_ledger.py')
        line = line.replace('tests/test_cob_reconciliation.py (or Health/tests/...)', 'tests/test_cob_reconciliation.py')
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _check_one(src: Path, folded: Path, rel: str) -> dict[str, Any] | None:
    a, b, src_rel, folded_rel = _resolve_pair(src, folded, rel)
    label = rel
    if not a.exists() or not b.exists():
        return {"path": label, "source_path": src_rel, "folded_path": folded_rel, "status": "missing", "source_exists": a.exists(), "folded_exists": b.exists()}
    if a.is_dir() or b.is_dir():
        return {"path": label, "source_path": src_rel, "folded_path": folded_rel, "status": "type_mismatch", "source_is_dir": a.is_dir(), "folded_is_dir": b.is_dir()}
    if a.stat().st_size > MAX_BYTES or b.stat().st_size > MAX_BYTES:
        return {"path": label, "source_path": src_rel, "folded_path": folded_rel, "status": "too_large", "source_bytes": a.stat().st_size, "folded_bytes": b.stat().st_size}
    ha, hb = sha256(a), sha256(b)
    if ha != hb:
        # Allow normalized comparison for layout-adapted files.
        if a.suffix in {'.py', '.md', '.sh'} or src_rel != folded_rel or src_rel.startswith("Health/"):
            try:
                ta = a.read_text(encoding="utf-8")
                tb = b.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                ta = tb = None
            if ta is not None and tb is not None:
                na, nb = _normalize_layout_text(ta), _normalize_layout_text(tb)
                if na == nb:
                    return None
                if src_rel != folded_rel or src_rel.startswith("Health/") or a.suffix == '.py':
                    return {"path": label, "source_path": src_rel, "folded_path": folded_rel, "status": "hash_mismatch", "normalized_hash_mismatch": True, "source_sha256": ha, "folded_sha256": hb, "source_norm_sha256": _sha256_text(na), "folded_norm_sha256": _sha256_text(nb)}
        return {"path": label, "source_path": src_rel, "folded_path": folded_rel, "status": "hash_mismatch", "source_sha256": ha, "folded_sha256": hb}
    return None


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Check drift between source and folded snapshot.")
    ap.add_argument("source_root")
    ap.add_argument("folded_root")
    ap.add_argument("paths", nargs="*", help="relative paths to compare (default: known critical paths)")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv[1:])
    src, folded = Path(args.source_root), Path(args.folded_root)
    paths = [p for p in args.paths if p != "--paths"] or list(DEFAULT_PATHS)
    errors: list[dict[str, Any]] = []
    if not src.exists():
        errors.append({"status": "missing_source_root", "path": str(src)})
    if not folded.exists():
        errors.append({"status": "missing_folded_root", "path": str(folded)})
    drift: list[dict[str, Any]] = []
    if not errors:
        for rel in paths:
            item = _check_one(src, folded, rel)
            if item:
                drift.append(item)
    result = {
        "schema_version": SCHEMA_VERSION,
        "ok": not errors and not drift,
        "source": str(src),
        "folded": str(folded),
        "checked": len(paths),
        "paths": paths,
        "drift": drift,
        "errors": errors,
    }
    payload = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(payload + "\n", encoding="utf-8")
        tmp.replace(out)
    print(payload)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
