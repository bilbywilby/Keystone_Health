"""SHA‑256 manifest builder and diff gate (stdlib‑only)."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path


def build_manifest(root: Path, excludes: list[str] | None = None) -> dict[str, str]:
    """Return {relative_path: sha256} for all files under root, excluding paths in *excludes*."""
    if excludes is None:
        excludes = []
    root = root.resolve()
    manifest: dict[str, str] = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        dirpath = Path(dirpath)
        for name in filenames:
            p = dirpath / name
            rel = p.relative_to(root)
            if any(rel.parts == e or str(rel).startswith(str(e) + "/") for e in excludes):
                continue
            digest = sha256_file(p)
            manifest[str(rel)] = digest
    return manifest


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def diff_manifests(a: dict[str, str], b: dict[str, str]) -> list[str]:
    """Return sorted list of relative paths that differ between two manifests."""
    both = set(a) & set(b)
    changed = [p for p in both if a[p] != b[p]]
    only_a = [p for p in set(a) - set(b)]
    only_b = [p for p in set(b) - set(a)]
    return sorted(changed + only_a + only_b)