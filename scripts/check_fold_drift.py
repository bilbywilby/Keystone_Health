#!/usr/bin/env python3
"""Check drift between a source repo and a folded snapshot (stdlib-only)."""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path

DEFAULT_PATHS = [
    "scripts/triage_bill_wizard_models.sh",
    "scripts/check_scenarios.py",
    "scripts/sanitize_eob.py",
    "examples/README.md",
]

def sha256(p: Path) -> str: return hashlib.sha256(p.read_bytes()).hexdigest()

def main(argv):
    if len(argv) < 3 or "-h" in argv or "--help" in argv:
        print("Usage: check_fold_drift.py <source_root> <folded_root> [--paths file ...]"); return 0 if len(argv)>1 else 1
    src, folded = Path(argv[1]), Path(argv[2])
    paths = [a for a in argv[3:] if a != "--paths"] or DEFAULT_PATHS
    drift = []
    for rel in paths:
        a,b = src/rel, folded/rel
        if not a.exists() or not b.exists():
            drift.append({"path": rel, "status": "missing", "source": a.exists(), "folded": b.exists()})
        elif sha256(a) != sha256(b):
            drift.append({"path": rel, "status": "hash_mismatch", "source_sha256": sha256(a), "folded_sha256": sha256(b)})
    result = {"source": str(src), "folded": str(folded), "checked": len(paths), "drift": drift}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if drift else 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
