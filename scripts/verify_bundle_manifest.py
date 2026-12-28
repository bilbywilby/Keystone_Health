#!/usr/bin/env python3
"""Verify a sha256sum-format bundle manifest (stdlib-only, fail-closed)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA_VERSION = "1.0"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(manifest_path: Path, root: Path) -> dict:
    errors = []
    entries = 0
    for line_no, line in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            errors.append({"line": line_no, "code": "malformed", "message": "expected '<sha256>  <path>'"})
            continue
        expected, rel = parts[0].strip().lower(), parts[1].strip()
        if rel.startswith("*"):
            rel = rel[1:]
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            errors.append({"line": line_no, "code": "bad_hash", "message": "invalid sha256 hex"})
            continue
        target = (root / rel).resolve()
        try:
            target.relative_to(root.resolve())
        except Exception:
            errors.append({"line": line_no, "code": "path_escape", "message": rel})
            continue
        if not target.exists() or not target.is_file():
            errors.append({"line": line_no, "code": "missing", "message": rel})
            continue
        actual = sha256_file(target)
        if actual != expected:
            errors.append({"line": line_no, "code": "mismatch", "message": rel, "expected": expected, "actual": actual})
            continue
        entries += 1
    return {"schema_version": SCHEMA_VERSION, "ok": not errors, "manifest": str(manifest_path), "root": str(root), "entries_verified": entries, "errors": errors}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Verify sha256sum-format bundle manifest.")
    ap.add_argument("manifest")
    ap.add_argument("--root", default=None, help="root dir for relative paths (default: manifest dir)")
    args = ap.parse_args(argv[1:])
    manifest = Path(args.manifest)
    root = Path(args.root) if args.root else manifest.parent
    try:
        if not manifest.exists():
            raise ValueError(f"manifest not found: {manifest}")
        result = verify(manifest, root)
    except Exception as e:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
