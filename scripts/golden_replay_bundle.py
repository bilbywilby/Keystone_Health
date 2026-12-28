#!/usr/bin/env python3
"""Manifest-pinned golden replay bundle (stdlib-only).

Builds or verifies a deterministic sha256sum-format manifest for selected files.
No timestamps are included in the manifest; callers may add bundle.json metadata.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _atomic_write_text(path: Path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_manifest_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, str(path))
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def build_manifest(root: Path, files: list[str]) -> str:
    lines = []
    for rel in sorted(files):
        p = (root / rel).resolve()
        if not str(p).startswith(str(root.resolve()) + os.sep) and p != root.resolve():
            raise ValueError(f"path escapes root: {rel}")
        if not p.is_file() or p.is_symlink():
            raise ValueError(f"missing or symlink: {rel}")
        lines.append(f"{sha256_file(p)}  {rel}")
    return "".join(line + "\n" for line in lines)


def verify_manifest(root: Path, manifest_path: Path) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    for i, raw in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        if "  " not in raw:
            errors.append({"line": str(i), "status": "bad_format"})
            continue
        expected, rel = raw.split("  ", 1)
        p = root / rel
        if not p.exists() or p.is_symlink() or not p.is_file():
            errors.append({"path": rel, "status": "missing_or_symlink"})
            continue
        actual = sha256_file(p)
        if actual != expected:
            errors.append({"path": rel, "status": "hash_mismatch", "expected": expected, "actual": actual})
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--root", default=".")
    b.add_argument("--out", required=True)
    b.add_argument("files", nargs="+")
    v = sub.add_parser("verify")
    v.add_argument("--root", default=".")
    v.add_argument("manifest")
    args = ap.parse_args(argv)

    if args.cmd == "build":
        root = Path(args.root)
        files = [f for f in args.files if f]
        text = build_manifest(root, files)
        out = Path(args.out)
        _atomic_write_text(out, text)
        print(json.dumps({"ok": True, "manifest": str(out), "files": len(files)}, ensure_ascii=False))
        return 0
    if args.cmd == "verify":
        root = Path(args.root)
        errors = verify_manifest(root, Path(args.manifest))
        ok = not errors
        print(json.dumps({"ok": ok, "manifest": args.manifest, "errors": errors}, ensure_ascii=False))
        return 0 if ok else 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
