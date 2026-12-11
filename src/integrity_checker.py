#!/usr/bin/env python3
"""Cryptographic integrity & fail-stop verifier for Zone 4 data pond exports.

Verifies:
1. MANIFEST.sha256 presence, file existence, byte sizes, and SHA-256 digests.
2. Linear hash chain across ``*_export.json`` records (``e_i.prev_hash == H(e_{i-1})``).
3. RFC 8785 canonical JSON formatting of exported JSON records.
4. Boundary PII hygiene (no raw ``patient`` object or SSN patterns).

Supports ``--dry-run`` (report mode) and ``--enforce`` (fail-stop non-zero exit).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from src.claims_registry_exporter import GENESIS_HASH, canonicalize_json_bytes

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_MANIFEST_LINE_RE = re.compile(r"^(\S+)\s+([0-9a-f]{64})\s+(\d+)$")


@dataclass(frozen=True, slots=True)
class IntegrityReport:
    manifest_path: Path
    checked_files: int
    chain_length: int
    errors: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_manifest(manifest_path: Path) -> IntegrityReport:
    """Verify MANIFEST.sha256, SHA-256 digests, linear hash chain, and PII hygiene."""
    errors: list[str] = []
    if not manifest_path.exists():
        return IntegrityReport(
            manifest_path=manifest_path,
            checked_files=0,
            chain_length=0,
            errors=(f"Manifest not found: {manifest_path}",),
        )

    export_dir = manifest_path.parent
    lines = [
        line.strip()
        for line in manifest_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not lines:
        return IntegrityReport(
            manifest_path=manifest_path,
            checked_files=0,
            chain_length=0,
            errors=("Manifest is empty.",),
        )

    checked_files = 0
    chain_records: list[tuple[str, bytes, dict]] = []

    for line_no, line in enumerate(lines, start=1):
        match = _MANIFEST_LINE_RE.match(line)
        if not match:
            errors.append(f"Malformed manifest entry on line {line_no}: {line}")
            continue

        filename, expected_hash, expected_size_str = match.groups()
        expected_size = int(expected_size_str)
        target = export_dir / filename
        if not target.exists():
            errors.append(f"FS1: Missing export file listed in manifest: {filename}")
            continue

        raw_bytes = target.read_bytes()
        checked_files += 1
        actual_size = len(raw_bytes)
        actual_hash = _sha256_bytes(raw_bytes)

        if actual_size != expected_size:
            errors.append(
                f"FS1: Byte size mismatch for {filename}: expected {expected_size}, got {actual_size}"
            )
        if actual_hash != expected_hash:
            errors.append(
                f"FS1: SHA-256 mismatch for {filename}: expected {expected_hash}, got {actual_hash}"
            )

        if filename.endswith("_export.json"):
            try:
                text = raw_bytes.decode("utf-8")
                obj = json.loads(text)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                errors.append(f"Invalid JSON in {filename}: {exc}")
                continue

            if "patient" in obj:
                errors.append(f"FS4: Raw 'patient' block detected in {filename}")
            if _SSN_RE.search(text):
                errors.append(f"FS4: SSN-like pattern detected in {filename}")

            try:
                canonical = canonicalize_json_bytes(obj)
                if canonical != raw_bytes:
                    errors.append(
                        f"RFC 8785 canonicalization mismatch in {filename}"
                    )
            except Exception as exc:
                errors.append(f"RFC 8785 canonicalization error in {filename}: {exc}")

            chain_records.append((filename, raw_bytes, obj))
        elif filename.endswith(".csv"):
            csv_text = raw_bytes.decode("utf-8", errors="replace")
            if _SSN_RE.search(csv_text):
                errors.append(f"FS4: SSN-like pattern detected in {filename}")

    # Verify linear hash chain across *_export.json records
    prev_digest = GENESIS_HASH
    for idx, (filename, raw_bytes, obj) in enumerate(chain_records):
        if obj.get("chain_index") != idx:
            errors.append(
                f"FS1: Chain index mismatch in {filename}: expected {idx}, got {obj.get('chain_index')}"
            )
        if obj.get("prev_hash") != prev_digest:
            errors.append(
                f"FS1: Linear prev_hash mismatch in {filename}: expected {prev_digest}, got {obj.get('prev_hash')}"
            )
        prev_digest = _sha256_bytes(raw_bytes)

    return IntegrityReport(
        manifest_path=manifest_path,
        checked_files=checked_files,
        chain_length=len(chain_records),
        errors=tuple(errors),
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.integrity_checker",
        description="Verify SHA-256 manifest and linear hash chain integrity.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/export/MANIFEST.sha256"),
        help="Path to MANIFEST.sha256 ledger.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Report integrity status without failing exit code on mismatch.",
    )
    mode.add_argument(
        "--enforce",
        action="store_true",
        help="Fail-stop mode: exit non-zero on any integrity violation.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    report = verify_manifest(args.manifest)

    if report.ok:
        print(
            f"INTEGRITY OK: {report.checked_files} files verified | "
            f"chain_length={report.chain_length} | mode={'dry-run' if args.dry_run else 'enforce'}"
        )
        return 0

    for err in report.errors:
        print(f"ERROR: {err}", file=sys.stderr)
    if args.dry_run:
        print(
            f"INTEGRITY DRY-RUN: {len(report.errors)} issue(s) detected.",
            file=sys.stderr,
        )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
