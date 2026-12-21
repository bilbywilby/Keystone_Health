#!/usr/bin/env python3
"""Prebuilt native artifact scanner for pure-stdlib integrity gates.

Detects ``.so`` shared objects (including versioned sonames such as
``libfoo.so.1``) and Python ``.whl`` archives in tracked/source trees while
pruning virtual environments, build outputs, and VCS internals in place so
large dependency trees are never traversed.

Exit codes: 0 = clean, 1 = forbidden artifacts found, 2 = bad root.
Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from collections.abc import Iterable, Sequence
from pathlib import Path

DEFAULT_IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv-ci",
        ".venv",
        "venv",
        "build",
        "app/build",
        ".gradle",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "node_modules",
        ".tox",
    }
)

_VERSIONED_SO_RE = re.compile(r"\.so(?:\.[0-9]+)+$", re.IGNORECASE)


@dataclass(frozen=True)
class ArtifactFinding:
    """Represents a detected prebuilt shared object (.so) or wheel (.whl) file."""

    path: str
    kind: str  # "so" or "whl"
    size_bytes: int
    is_symlink: bool


def classify_artifact(filename: str) -> str | None:
    """Return 'whl' or 'so' if filename matches a wheel or shared library, else None."""
    lower = filename.strip().lower()
    if not lower:
        return None
    if lower.endswith(".whl"):
        return "whl"
    if lower.endswith(".so") or _VERSIONED_SO_RE.search(lower) is not None:
        return "so"
    return None


def _normalize_ignored_dirs(
    ignored_dirs: Iterable[str] | None,
) -> tuple[set[str], set[str]]:
    raw_entries = (
        DEFAULT_IGNORED_DIRS
        if ignored_dirs is None
        else {entry.strip() for entry in ignored_dirs if entry and entry.strip()}
    )
    single_names: set[str] = set()
    rel_paths: set[str] = set()
    for entry in raw_entries:
        normalized = entry.strip("/").replace("\\", "/")
        if not normalized:
            continue
        if "/" in normalized:
            rel_paths.add(normalized)
        else:
            single_names.add(normalized)
    return single_names, rel_paths


def scan_prebuilt_artifacts(
    root_dir: str | Path,
    ignored_dirs: Iterable[str] | None = None,
    follow_symlinks: bool = False,
) -> list[ArtifactFinding]:
    """Scan root_dir for .so and .whl files while pruning ignored directories."""
    root_path = Path(root_dir)
    if not root_path.exists() or not root_path.is_dir():
        raise FileNotFoundError(
            f"Repository root directory does not exist: {root_path}"
        )

    single_ignored, rel_ignored = _normalize_ignored_dirs(ignored_dirs)
    findings: list[ArtifactFinding] = []
    resolved_root = root_path.resolve()

    for current_root, dirnames, filenames in os.walk(
        resolved_root, topdown=True, followlinks=follow_symlinks
    ):
        current_path = Path(current_root)
        try:
            rel_current = current_path.relative_to(resolved_root).as_posix()
        except ValueError:
            rel_current = ""
        if rel_current == ".":
            rel_current = ""

        kept_dirs: list[str] = []
        for dname in sorted(dirnames):
            rel_child = f"{rel_current}/{dname}" if rel_current else dname
            if dname in single_ignored or rel_child in rel_ignored:
                continue
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            kind = classify_artifact(fname)
            if kind is None:
                continue
            full_file = current_path / fname
            is_link = full_file.is_symlink()
            try:
                stat_result = (
                    full_file.stat() if follow_symlinks else os.lstat(full_file)
                )
                size_bytes = int(stat_result.st_size)
            except OSError:
                size_bytes = 0

            rel_file = f"{rel_current}/{fname}" if rel_current else fname
            findings.append(
                ArtifactFinding(
                    path=rel_file,
                    kind=kind,
                    size_bytes=size_bytes,
                    is_symlink=is_link,
                )
            )

    findings.sort(key=lambda item: (item.path, item.kind))
    return findings


def format_findings_text(
    findings: Sequence[ArtifactFinding], root_dir: str | Path
) -> str:
    """Format scan findings into a deterministic human-readable report."""
    root_str = str(root_dir)
    if not findings:
        return f"OK: No prebuilt .so or .whl artifacts found under {root_str}."
    lines = [f"FAIL: Found {len(findings)} prebuilt artifact(s) under {root_str}:"]
    for item in findings:
        link_tag = " [symlink]" if item.is_symlink else ""
        lines.append(
            f"  - [{item.kind}] {item.path} ({item.size_bytes} bytes){link_tag}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning 0 when clean, 1 when artifacts exist, 2 on bad root."""
    parser = argparse.ArgumentParser(
        description="Scan a repository tree for prebuilt .so and .whl files."
    )
    parser.add_argument(
        "root_dir",
        nargs="?",
        default=".",
        help="Repository root directory to scan (default: current directory).",
    )
    parser.add_argument(
        "--ignore-dir",
        action="append",
        default=[],
        metavar="DIR",
        help="Additional directory name or relative path to ignore (repeatable).",
    )
    parser.add_argument(
        "--replace-ignores",
        action="store_true",
        help="Use only --ignore-dir values instead of merging with defaults.",
    )
    parser.add_argument(
        "--follow-symlinks",
        action="store_true",
        help="Follow directory and file symlinks during traversal.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit structured JSON output instead of plain text.",
    )

    args = parser.parse_args(list(argv) if argv is not None else None)
    combined_ignores: set[str] | None
    if args.replace_ignores:
        combined_ignores = set(args.ignore_dir)
    elif args.ignore_dir:
        combined_ignores = set(DEFAULT_IGNORED_DIRS) | set(args.ignore_dir)
    else:
        combined_ignores = None

    try:
        findings = scan_prebuilt_artifacts(
            args.root_dir,
            ignored_dirs=combined_ignores,
            follow_symlinks=args.follow_symlinks,
        )
    except FileNotFoundError as exc:
        if args.as_json:
            print(
                json.dumps({"ok": False, "error": str(exc), "findings": []}, indent=2)
            )
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.as_json:
        payload = {
            "ok": len(findings) == 0,
            "root_dir": str(args.root_dir),
            "count": len(findings),
            "findings": [asdict(item) for item in findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        print(format_findings_text(findings, args.root_dir))

    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
