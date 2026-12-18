#!/usr/bin/env python3
"""Generate and verify MANIFEST.sha256 for this repository.

Paths are ordered with C-locale byte ordering (LC_ALL=C equivalent), the
manifest excludes itself, and writes are atomic (mkstemp + fsync + os.replace).

Usage:
  manifest_tool.py write            regenerate MANIFEST.sha256 from tracked files
  manifest_tool.py check            verify every entry; report missing/extra files
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

MANIFEST_NAME = "MANIFEST.sha256"
EXCLUDED_NAMES = {MANIFEST_NAME, "local.properties", "keystore.properties"}
EXCLUDED_DIRS = {".git", ".gradle", "build", "__pycache__", ".venv-ci"}


def tracked_files(repo: Path) -> list[str]:
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=str(repo))
    return [p.decode() for p in raw.split(b"\x00") if p]


def repo_files(repo: Path) -> list[str]:
    """Tracked files plus untracked-but-not-ignored files."""
    tracked = set(tracked_files(repo))
    others = subprocess.check_output(
        ["git", "ls-files", "-z", "--others", "--exclude-standard"], cwd=str(repo)
    )
    for raw in others.split(b"\x00"):
        if raw:
            tracked.add(raw.decode())
    return sorted(tracked)


def included(rel: str) -> bool:
    parts = Path(rel).parts
    if any(part in EXCLUDED_DIRS for part in parts):
        return False
    return Path(rel).name not in EXCLUDED_NAMES


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_lines(repo: Path) -> list[str]:
    records = []
    for rel in repo_files(repo):
        if not included(rel):
            continue
        target = repo / rel
        if target.is_symlink():
            raise SystemExit(f"ERROR: refusing symlink: {rel}")
        if target.is_file():
            records.append((rel, digest(target)))
    records.sort(key=lambda item: item[0].encode("utf-8"))  # LC_ALL=C byte order
    return [f"{d}  {p}" for p, d in records]


def atomic_write(path: Path, text: str, mode: int = 0o600) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_manifest_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def cmd_write(repo: Path) -> int:
    lines = build_lines(repo)
    atomic_write(repo / MANIFEST_NAME, "".join(line + "\n" for line in lines))
    print(f"wrote {len(lines)} entries to {repo / MANIFEST_NAME}")
    return 0


def cmd_check(repo: Path) -> int:
    manifest = repo / MANIFEST_NAME
    if not manifest.is_file() or manifest.is_symlink():
        print(f"ERROR: {manifest} missing or a symlink", file=sys.stderr)
        return 1
    expected: dict[str, str] = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if len(line) < 67 or line[64] != " " or line[65] != " ":
            print(f"ERROR: malformed manifest line: {line[:80]}", file=sys.stderr)
            return 1
        expected[line[66:]] = line[:64]

    current = {line[66:]: line[:64] for line in build_lines(repo)}

    missing = sorted(set(expected) - set(current))
    extra = sorted(set(current) - set(expected))
    changed = sorted(p for p in set(expected) & set(current) if expected[p] != current[p])
    if missing or extra or changed:
        for p in missing[:10]:
            print(f"MISSING {p}", file=sys.stderr)
        for p in extra[:10]:
            print(f"EXTRA   {p}", file=sys.stderr)
        for p in changed[:10]:
            print(f"CHANGED {p}", file=sys.stderr)
        return 1
    print(f"manifest OK: {len(expected)} entries")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="manifest_tool")
    parser.add_argument("command", choices=("write", "check"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    if not (repo / ".git").exists():
        print(f"ERROR: not a git repository: {repo}", file=sys.stderr)
        return 1
    return cmd_write(repo) if args.command == "write" else cmd_check(repo)


if __name__ == "__main__":
    raise SystemExit(main())
