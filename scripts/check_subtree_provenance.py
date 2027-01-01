#!/usr/bin/env python3
"""Verify or record SHA-256 provenance for the folded keystone-audit subtree.

Usage:
  python3 scripts/check_subtree_provenance.py .            # verify against keystone-audit/PROVENANCE.json
  python3 scripts/check_subtree_provenance.py . --write    # regenerate keystone-audit/PROVENANCE.json
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SUBTREE = "keystone-audit"
PROVENANCE_REL = "keystone-audit/PROVENANCE.json"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _collect_subtree_entries(repo_root: Path) -> list[dict[str, object]]:
    subtree_dir = repo_root / SUBTREE
    if not subtree_dir.is_dir():
        raise FileNotFoundError(f"Missing folded subtree directory: {subtree_dir}")

    proc = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z", SUBTREE],
        check=True,
        stdout=subprocess.PIPE,
    )
    rels = sorted(
        (
            p.decode("utf-8")
            for p in proc.stdout.split(b"\x00")
            if p and p.decode("utf-8") != PROVENANCE_REL
        ),
        key=lambda r: r.encode("utf-8"),
    )
    # Also include untracked regular files inside keystone-audit if not yet staged
    if not rels:
        rels = sorted(
            (
                p.relative_to(repo_root).as_posix()
                for p in subtree_dir.rglob("*")
                if p.is_file()
                and "__pycache__" not in p.parts
                and p.relative_to(repo_root).as_posix() != PROVENANCE_REL
            ),
            key=lambda r: r.encode("utf-8"),
        )

    entries: list[dict[str, object]] = []
    for rel in rels:
        full = repo_root / rel
        if full.is_symlink() or not full.is_file():
            raise RuntimeError(f"Refusing non-regular or symlinked file in subtree: {rel}")
        raw = full.read_bytes()
        entries.append(
            {
                "path": rel,
                "bytes": len(raw),
                "sha256": _sha256_bytes(raw),
            }
        )
    return entries


def _tree_digest(entries: list[dict[str, object]]) -> str:
    payload = "".join(f"{e['sha256']}  {e['path']}\n" for e in entries).encode("utf-8")
    return _sha256_bytes(payload)


def _upstream_head(repo_root: Path) -> str | None:
    for cand in (
        repo_root.parent / "projects" / "keystone-audit",
        Path.home() / "projects" / "keystone-audit",
        Path.home() / "keystone-audit",
    ):
        if (cand / ".git").exists():
            proc = subprocess.run(
                ["git", "-C", str(cand), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0:
                return proc.stdout.strip()
    return None


def main(argv: list[str]) -> int:
    write_mode = "--write" in argv
    args = [a for a in argv[1:] if a != "--write"]
    repo_root = Path(args[0] if args else ".").resolve()
    prov_path = repo_root / PROVENANCE_REL

    entries = _collect_subtree_entries(repo_root)
    tree_sha = _tree_digest(entries)

    if write_mode:
        upstream_sha = _upstream_head(repo_root)
        doc = {
            "schema_version": "1.0",
            "subtree": SUBTREE,
            "file_count": len(entries),
            "tree_sha256": tree_sha,
            "upstream_commit": upstream_sha,
            "files": entries,
        }
        raw = (json.dumps(doc, indent=2, sort_keys=False) + "\n").encode("utf-8")
        fd, tmp = tempfile.mkstemp(prefix=".PROVENANCE.", dir=str(prov_path.parent))
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, prov_path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        print(f"WROTE {PROVENANCE_REL}: {len(entries)} files, tree_sha256={tree_sha}")
        return 0

    if not prov_path.is_file():
        print(f"ERROR: Missing {PROVENANCE_REL}", file=sys.stderr)
        return 1

    recorded = json.loads(prov_path.read_text(encoding="utf-8"))
    if recorded.get("tree_sha256") != tree_sha or recorded.get("file_count") != len(entries):
        print(
            f"ERROR: Subtree provenance drift in {SUBTREE}: "
            f"expected {recorded.get('file_count')} files ({recorded.get('tree_sha256')}), "
            f"got {len(entries)} files ({tree_sha})",
            file=sys.stderr,
        )
        return 1

    print(f"OK: {SUBTREE} provenance verified ({len(entries)} files, tree_sha256={tree_sha[:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
