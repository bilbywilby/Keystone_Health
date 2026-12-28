#!/usr/bin/env python3
"""Verify MANIFEST.sha256 against git ls-files and fail on missing or extra entries."""

import hashlib
import os
import re
import subprocess
import sys

HEX_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _tracked_files(repo_root: str) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", repo_root, "ls-files", "-z"],
        check=True,
        stdout=subprocess.PIPE,
    )
    paths = [p.decode("utf-8") for p in proc.stdout.split(b"\x00") if p]
    return sorted(
        (p for p in paths if p != "MANIFEST.sha256"),
        key=lambda rel: rel.encode("utf-8"),
    )


def _parse_manifest(manifest_path: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    with open(manifest_path, "r", encoding="utf-8", newline="") as fh:
        for lineno, raw_line in enumerate(fh, start=1):
            line = raw_line.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("  ", 1)
            if len(parts) != 2:
                raise ValueError(f"Malformed manifest line {lineno}: missing '  ' separator")
            digest, rel = parts
            if not HEX_SHA256_RE.match(digest):
                raise ValueError(f"Malformed manifest line {lineno}: invalid SHA-256 digest")
            if not rel or rel == "MANIFEST.sha256":
                raise ValueError(f"Invalid manifest path on line {lineno}: {rel!r}")
            if rel in entries:
                raise ValueError(f"Duplicate manifest entry on line {lineno}: {rel!r}")
            entries[rel] = digest
    return entries


def _sha256_file(path: str) -> str:
    st = os.lstat(path)
    if os.path.islink(path) or not (st.st_mode & 0o100000):
        raise RuntimeError(f"Refusing non-regular or symlinked file: {path}")
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_git_blob(repo_root: str, rel: str) -> str | None:
    """Hash the committed blob content (canonical). Handles eol attribute drift."""
    try:
        proc = subprocess.run(
            ["git", "-C", repo_root, "ls-tree", "-r", "-z", "HEAD", "--", rel],
            check=True, stdout=subprocess.PIPE,
        )
        raw = proc.stdout.split(b"\x00")[0]
        if not raw:
            return None
        meta, _ = raw.split(b"\t", 1)
        _, obj_type, obj_sha = meta.decode("ascii").split(" ")
        if obj_type != "blob":
            return None
        blob = subprocess.run(
            ["git", "-C", repo_root, "cat-file", "blob", obj_sha],
            check=True, stdout=subprocess.PIPE,
        ).stdout
        return hashlib.sha256(blob).hexdigest()
    except Exception:
        return None


def verify_manifest(repo_root: str = ".") -> int:
    root = os.path.realpath(repo_root)
    manifest_path = os.path.join(root, "MANIFEST.sha256")
    if not os.path.isfile(manifest_path):
        print(f"ERROR: Missing MANIFEST.sha256 at {manifest_path}", file=sys.stderr)
        return 1

    tracked = _tracked_files(root)
    tracked_set = set(tracked)
    manifest = _parse_manifest(manifest_path)
    manifest_set = set(manifest.keys())

    missing = sorted(tracked_set - manifest_set, key=lambda rel: rel.encode("utf-8"))
    extra = sorted(manifest_set - tracked_set, key=lambda rel: rel.encode("utf-8"))

    errors: list[str] = []
    for rel in missing:
        errors.append(f"MISSING in manifest: {rel}")
    for rel in extra:
        errors.append(f"EXTRA in manifest: {rel}")

    for rel in tracked:
        expected = manifest.get(rel)
        if expected is None:
            continue
        full_path = os.path.join(root, rel)
        try:
            actual = _sha256_file(full_path)
        except OSError as exc:
            errors.append(f"UNREADABLE tracked file: {rel} ({exc})")
            continue
        if actual != expected:
            blob_hash = _sha256_git_blob(root, rel)
            if blob_hash != expected:
                errors.append(f"MISMATCH {rel}: expected {expected}, got {actual}")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"OK: {len(tracked)} tracked files verified against MANIFEST.sha256")
    return 0


if __name__ == "__main__":
    sys.exit(verify_manifest(sys.argv[1] if len(sys.argv) > 1 else "."))
