#!/usr/bin/env python3
"""Verify .githooks/pre-push parity and MANIFEST.sha256 across Git branches."""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from typing import Dict, List, Tuple

MANIFEST_PATH = "MANIFEST.sha256"
HOOK_PATH = ".githooks/pre-push"
MANIFEST_LINE_RE = re.compile(r"^([0-9a-f]{64})  (.+)$")

# Same exclusions as manifest_tool.py / .githooks/pre-push: these paths are
# never part of the root ledger.
EXCLUDED_NAMES = {MANIFEST_PATH, "local.properties", "keystore.properties"}
EXCLUDED_DIRS = {".git", ".gradle", "build", "__pycache__", ".venv-ci"}


def included(rel: str) -> bool:
    parts = rel.split("/")
    if any(part in EXCLUDED_DIRS for part in parts):
        return False
    return rel.rsplit("/", 1)[-1] not in EXCLUDED_NAMES


def git_bytes(args: List[str]) -> bytes:
    proc = subprocess.run(
        ["git", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed ({proc.returncode}): "
            f"{proc.stderr.decode('utf-8', errors='replace').strip()}"
        )
    return proc.stdout


def list_refs(pattern: str) -> List[str]:
    out = git_bytes(["for-each-ref", "--format=%(refname)", pattern]).decode("utf-8")
    refs = [line.strip() for line in out.splitlines() if line.strip()]
    refs.sort(key=lambda s: s.encode("utf-8"))
    return refs


def read_tree_blobs(ref: str) -> Dict[str, Tuple[str, bytes]]:
    """Return {path: (mode, raw_bytes)} for regular files/executables in ref."""
    raw = git_bytes(["ls-tree", "-r", "-z", ref])
    entries: Dict[str, Tuple[str, bytes]] = {}
    for record in raw.split(b"\x00"):
        if not record:
            continue
        meta, path_b = record.split(b"\t", 1)
        parts = meta.decode("utf-8").split()
        mode, obj_type, oid = parts[0], parts[1], parts[2]
        path = path_b.decode("utf-8")
        if obj_type == "blob" and mode in ("100644", "100755"):
            blob = git_bytes(["cat-file", "blob", oid])
            entries[path] = (mode, blob)
        elif mode == "120000":
            raise ValueError(f"{ref}: symlink not allowed in tracked tree: {path}")
    return entries


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_manifest(blob: bytes) -> Tuple[List[Tuple[str, str]], Dict[str, str]]:
    text = blob.decode("utf-8")
    if text and not text.endswith("\n"):
        raise ValueError("MANIFEST.sha256 must end with a single newline")
    lines = text.splitlines()
    if not lines:
        raise ValueError("MANIFEST.sha256 is empty")

    rows: List[Tuple[str, str]] = []
    mapping: Dict[str, str] = {}
    for idx, line in enumerate(lines, start=1):
        match = MANIFEST_LINE_RE.match(line)
        if not match:
            raise ValueError(f"MANIFEST.sha256:{idx}: malformed entry")
        digest, path = match.group(1), match.group(2)
        if path in mapping:
            raise ValueError(f"MANIFEST.sha256:{idx}: duplicate path {path}")
        rows.append((digest, path))
        mapping[path] = digest

    expected_order = sorted(rows, key=lambda item: (item[1].encode("utf-8"), item[0]))
    if rows != expected_order:
        raise ValueError("MANIFEST.sha256 is not sorted by LC_ALL=C path order")
    return rows, mapping


def verify_ref(ref: str) -> str:
    blobs = read_tree_blobs(ref)
    if HOOK_PATH not in blobs:
        raise ValueError(f"{ref}: missing {HOOK_PATH}")
    if MANIFEST_PATH not in blobs:
        raise ValueError(f"{ref}: missing {MANIFEST_PATH}")

    hook_digest = sha256_hex(blobs[HOOK_PATH][1])
    _, manifest_map = parse_manifest(blobs[MANIFEST_PATH][1])

    if manifest_map.get(HOOK_PATH) != hook_digest:
        raise ValueError(
            f"{ref}: {MANIFEST_PATH} digest for {HOOK_PATH} "
            f"({manifest_map.get(HOOK_PATH)}) != actual ({hook_digest})"
        )

    manifest_paths = set(manifest_map.keys())
    tree_paths = {p for p in blobs if included(p)} - {MANIFEST_PATH}
    missing_in_manifest = sorted(tree_paths - manifest_paths)
    extra_in_manifest = sorted(manifest_paths - tree_paths)
    if missing_in_manifest or extra_in_manifest:
        raise ValueError(
            f"{ref}: MANIFEST.sha256 mismatch "
            f"(missing={missing_in_manifest}, extra={extra_in_manifest})"
        )

    for path, expected_digest in manifest_map.items():
        actual_digest = sha256_hex(blobs[path][1])
        if actual_digest != expected_digest:
            raise ValueError(f"{ref}: checksum mismatch for {path}")

    return hook_digest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-ref", required=True)
    parser.add_argument("--ref-pattern", default="refs/heads/*")
    args = parser.parse_args()

    refs = list_refs(args.ref_pattern)
    if not refs:
        print(f"ERROR: no refs matched {args.ref_pattern}", file=sys.stderr)
        return 1

    try:
        baseline_hook_digest = verify_ref(args.baseline_ref)
        failures: List[str] = []
        for ref in refs:
            try:
                hook_digest = verify_ref(ref)
                if hook_digest != baseline_hook_digest:
                    failures.append(
                        f"{ref}: {HOOK_PATH} digest {hook_digest} != "
                        f"{args.baseline_ref} ({baseline_hook_digest})"
                    )
                else:
                    print(f"OK  {ref}  hook={hook_digest[:12]}")
            except Exception as exc:  # noqa: BLE001
                failures.append(str(exc))
    except Exception as exc:
        print(f"FAIL baseline {args.baseline_ref}: {exc}", file=sys.stderr)
        return 1

    if failures:
        for err in failures:
            print(f"FAIL {err}", file=sys.stderr)
        return 1

    print(f"PASS verified {len(refs)} refs against {args.baseline_ref}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
