#!/usr/bin/env python3
"""Manifest verification and generation for the Keystone handover gate.

``manifest-check`` enforces the same invariants as the CI workflow:

* ``MANIFEST.sha256`` exists, is a regular file, and has mode 0600.
* Every line is ``<64 lowercase hex>  <relative path>``.
* Paths are relative, contain no ``..`` component, are not the manifest
  itself, and do not end in ``.tmp``.
* No path component is a symlink, and the resolved target stays inside the
  repository root.
* Each target is a regular file whose SHA-256 digest matches, compared with
  :func:`hmac.compare_digest`.
* Paths are unique and sorted in ``LC_ALL=C`` order.
* The guarded handover files are all present.

``manifest-write`` regenerates the manifest atomically (mkstemp, fsync,
chmod 0600, os.replace) from the default entry list or explicit ``--entry``
values.  Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import re
import stat
import sys
import tempfile
from collections.abc import Iterable, Sequence
from pathlib import Path

MANIFEST_NAME = "MANIFEST.sha256"
LINE_RE = re.compile(r"^([0-9a-f]{64})  (.+)$")
CHUNK_SIZE = 65536

GUARDED_FILES = frozenset(
    {
        "project_HANDOVER.json",
        "validate_project_handover.py",
        "docs/schemas/project_HANDOVER.schema.json",
        "tests/test_project_handover.py",
    }
)

DEFAULT_ENTRIES = (
    ".github/workflows/handover-gate.yml",
    "HANDOVER.json",
    "docs/schemas/project_HANDOVER.schema.json",
    "project_HANDOVER.json",
    "tests/test_project_handover.py",
    "validate_project_handover.py",
)


class ManifestError(Exception):
    """Raised when a manifest cannot be read, validated, or written."""


def _resolve_root(repo_root: Path | str) -> Path:
    root = Path(repo_root).resolve()
    if not root.is_dir():
        raise ManifestError(f"repository root is not a directory: {root}")
    return root


def _normalize_entry(rel_path: str) -> str:
    if not rel_path:
        raise ManifestError("empty manifest path")
    if os.path.isabs(rel_path):
        raise ManifestError(f"absolute manifest path: {rel_path}")
    if rel_path.endswith("/"):
        raise ManifestError(f"directory manifest path: {rel_path}")
    norm = os.path.normpath(rel_path)
    if norm in (".", MANIFEST_NAME) or ".." in Path(norm).parts:
        raise ManifestError(f"invalid manifest path: {rel_path}")
    if norm.endswith(".tmp"):
        raise ManifestError(f"temporary manifest path: {rel_path}")
    return norm


def _symlink_component(repo_root: Path, rel_path: str) -> Path | None:
    probe = repo_root
    for part in Path(rel_path).parts:
        probe = probe / part
        if probe.is_symlink():
            return probe
    return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def check_manifest(repo_root: Path | str) -> list[str]:
    """Return a list of manifest errors (empty means the manifest is valid)."""
    root = _resolve_root(repo_root)
    manifest = root / MANIFEST_NAME
    errors: list[str] = []

    if manifest.is_symlink() or not manifest.is_file():
        return [f"{MANIFEST_NAME} is missing, not a regular file, or a symlink"]

    mode = stat.S_IMODE(manifest.stat().st_mode)
    if mode != 0o600:
        errors.append(f"{MANIFEST_NAME} mode is {mode:04o}, expected 0600")

    seen: list[str] = []
    with manifest.open("r", encoding="utf-8") as handle:
        for lineno, raw_line in enumerate(handle, start=1):
            line = raw_line.rstrip("\r\n")
            if not line:
                continue
            match = LINE_RE.match(line)
            if not match:
                errors.append(f"line {lineno}: malformed manifest entry")
                continue
            expected_hex, rel_path = match.groups()
            try:
                norm = _normalize_entry(rel_path)
            except ManifestError as exc:
                errors.append(f"line {lineno}: {exc}")
                continue
            if norm in seen:
                errors.append(f"line {lineno}: duplicate path: {norm}")
                continue
            seen.append(norm)

            symlink = _symlink_component(root, norm)
            if symlink is not None:
                errors.append(f"line {lineno}: symlink in path: {symlink}")
                continue

            candidate = root / norm
            try:
                resolved = candidate.resolve()
                resolved.relative_to(root)
            except (OSError, ValueError):
                errors.append(f"line {lineno}: path escapes repository: {norm}")
                continue
            if not resolved.is_file():
                errors.append(f"line {lineno}: not a regular file: {norm}")
                continue
            try:
                actual_hex = _sha256_file(resolved)
            except OSError as exc:
                errors.append(f"line {lineno}: cannot read {norm}: {exc}")
                continue
            if not hmac.compare_digest(expected_hex, actual_hex):
                errors.append(f"line {lineno}: SHA-256 mismatch: {norm}")

    if seen != sorted(seen):
        errors.append("manifest paths are not in LC_ALL=C order")

    missing = sorted(GUARDED_FILES - set(seen))
    if missing:
        errors.append(f"guarded files missing from manifest: {missing}")

    return errors


def write_manifest(
    repo_root: Path | str,
    entries: Iterable[str] | None = None,
) -> Path:
    """Atomically write a sorted, 0600 manifest and return its path."""
    root = _resolve_root(repo_root)
    selected = list(entries) if entries is not None else list(DEFAULT_ENTRIES)
    if not selected:
        raise ManifestError("no manifest entries supplied")

    normalized: list[str] = []
    for rel_path in selected:
        norm = _normalize_entry(rel_path)
        if norm in normalized:
            raise ManifestError(f"duplicate manifest entry: {norm}")
        normalized.append(norm)

    lines: list[str] = []
    for norm in sorted(normalized, key=lambda value: value.encode("utf-8")):
        target = root / norm
        if target.is_symlink() or not target.is_file():
            raise ManifestError(f"missing or symlinked manifest target: {norm}")
        lines.append(f"{_sha256_file(target)}  {norm}")

    manifest = root / MANIFEST_NAME
    content = "\n".join(lines) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".manifest_", dir=str(root))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, manifest)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return manifest


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="repo_verify.py")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("manifest-check", help="verify MANIFEST.sha256")
    check.add_argument("--repo-root", type=Path, default=Path("."))

    write = subparsers.add_parser("manifest-write", help="regenerate MANIFEST.sha256")
    write.add_argument("--repo-root", type=Path, default=Path("."))
    write.add_argument(
        "--entry",
        action="append",
        dest="entries",
        help="manifest entry to record (repeatable; defaults to the handover set)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "manifest-check":
            errors = check_manifest(args.repo_root)
            if errors:
                print(
                    f"FAIL: {len(errors)} manifest error(s) in {MANIFEST_NAME}:",
                    file=sys.stderr,
                )
                for error in errors:
                    print(f"  - {error}", file=sys.stderr)
                return 1
            print(f"OK: {MANIFEST_NAME} verified.")
            return 0
        path = write_manifest(args.repo_root, args.entries)
        print(f"Wrote {path} (mode 0600).")
        return 0
    except (ManifestError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
