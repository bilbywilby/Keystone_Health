"""CLI runner and JSONL audit serializer for appeal routing.

Deterministic JSONL records, atomic 0600 writes in 0700 directories with
symlink refusal, LC_ALL=C path-sorted MANIFEST.sha256 generation and
constant-time verification. Standard library only.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from src.appeal_router import AppealFacts, route_tracks

SCHEMA_VERSION = "1.0.0"


def _refuse_symlink(path: Path) -> None:
    """Reject symlink targets or symlink parent components before filesystem writes."""
    if path.is_symlink():
        raise ValueError(f"Refusing symlink target: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ValueError(f"Refusing symlink ancestor: {parent}")


def _ensure_private_dir(directory: Path) -> None:
    """Create parent directories with 0700 mode after symlink checks."""
    _refuse_symlink(directory)
    if not directory.exists():
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    os.chmod(directory, 0o700)


def atomic_write_bytes(target: Path, data: bytes, mode: int = 0o600) -> None:
    """Atomically write bytes via mkstemp + fsync + chmod + os.replace."""
    _refuse_symlink(target)
    _ensure_private_dir(target.parent)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as handle:
            fd = -1
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
        os.chmod(target, mode)
    finally:
        if fd != -1:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def sha256_bytes(data: bytes) -> str:
    """Lowercase hexadecimal SHA-256 digest."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    """Stream a file through SHA-256 without loading it into memory."""
    if path.is_symlink():
        raise ValueError(f"Refusing symlink file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def build_audit_record(
    raw_facts: Mapping[str, Any] | AppealFacts,
    *,
    case_id: str | None = None,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    """Deterministic audit record: normalized facts, tracks and payload SHA-256."""
    facts = AppealFacts.from_mapping(raw_facts)
    tracks = route_tracks(facts)
    timestamp = recorded_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    core_payload = {
        "schemaVersion": SCHEMA_VERSION,
        "caseId": case_id,
        "recordedAt": timestamp,
        "facts": facts.to_dict(),
        "tracks": tracks,
    }
    canonical_core = json.dumps(core_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    return {**core_payload, "recordSha256": sha256_bytes(canonical_core)}


def serialize_jsonl_records(records: Iterable[Mapping[str, Any]]) -> str:
    """Serialize audit records into deterministic newline-delimited JSON."""
    lines = [
        json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        for record in records
    ]
    return ("\n".join(lines) + "\n") if lines else ""


def write_jsonl_ledger(
    ledger_path: Path,
    records: Iterable[Mapping[str, Any]],
    *,
    append: bool = False,
) -> list[dict[str, Any]]:
    """Write or append JSONL records atomically with 0600 permissions."""
    existing_lines: list[str] = []
    if append and ledger_path.exists():
        _refuse_symlink(ledger_path)
        raw_existing = ledger_path.read_text(encoding="utf-8")
        existing_lines = [line for line in raw_existing.splitlines() if line.strip()]

    materialized = [dict(rec) for rec in records]
    new_lines = [
        json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        for rec in materialized
    ]
    all_lines = existing_lines + new_lines
    payload = ("\n".join(all_lines) + "\n") if all_lines else ""
    atomic_write_bytes(ledger_path, payload.encode("utf-8"), mode=0o600)
    return materialized


def write_sha256_manifest(
    manifest_path: Path,
    files: Iterable[Path],
    base_dir: Path | None = None,
) -> str:
    """Write an LC_ALL=C path-sorted sha256sum manifest atomically."""
    root = (base_dir or manifest_path.parent).resolve()
    entries: list[tuple[str, str]] = []
    for file_path in files:
        resolved_file = file_path.resolve()
        if file_path.is_symlink() or resolved_file.is_symlink():
            raise ValueError(f"Refusing symlink in manifest: {file_path}")
        try:
            rel_path = resolved_file.relative_to(root).as_posix()
        except ValueError:
            rel_path = file_path.as_posix()
        entries.append((rel_path, sha256_file(resolved_file)))

    entries.sort(key=lambda item: item[0].encode("utf-8"))
    content = "".join(f"{digest}  {rel_path}\n" for rel_path, digest in entries)
    atomic_write_bytes(manifest_path, content.encode("utf-8"), mode=0o600)
    return content


def verify_sha256_manifest(
    manifest_path: Path,
    base_dir: Path | None = None,
) -> tuple[bool, list[str]]:
    """Verify a MANIFEST.sha256 using constant-time digest comparison."""
    if manifest_path.is_symlink():
        return False, [f"Symlink manifest refused: {manifest_path}"]
    if not manifest_path.exists():
        return False, [f"Manifest not found: {manifest_path}"]

    root = (base_dir or manifest_path.parent).resolve()
    errors: list[str] = []
    lines = manifest_path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return False, ["Manifest is empty"]

    for line_no, line in enumerate(lines, start=1):
        if "  " not in line:
            errors.append(f"Line {line_no}: malformed manifest entry")
            continue
        expected_digest, rel_path = line.split("  ", 1)
        if len(expected_digest) != 64 or any(c not in "0123456789abcdefABCDEF" for c in expected_digest):
            errors.append(f"Line {line_no}: invalid SHA-256 digest for {rel_path}")
            continue

        rel = Path(rel_path)
        if rel.is_absolute() or ".." in rel.parts:
            errors.append(f"Line {line_no}: unsafe path {rel_path}")
            continue
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            errors.append(f"Line {line_no}: path escapes base directory {rel_path}")
            continue
        if target.is_symlink() or (root / rel).is_symlink():
            errors.append(f"Line {line_no}: symlink refused for {rel_path}")
            continue
        if not target.is_file():
            errors.append(f"Line {line_no}: missing target file {rel_path}")
            continue
        actual_digest = sha256_file(target)
        if not hmac.compare_digest(expected_digest.lower(), actual_digest.lower()):
            errors.append(f"Line {line_no}: digest mismatch for {rel_path}")

    return (len(errors) == 0), errors


def _load_json_input(source: str) -> Any:
    """Load a JSON payload from a file path or '-' for stdin."""
    if source == "-":
        return json.loads(sys.stdin.read())
    path = Path(source)
    if path.is_symlink():
        raise ValueError(f"Refusing symlink input file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _load_batch_inputs(source: str) -> list[dict[str, Any]]:
    """Load a JSON list of objects or newline-delimited JSON objects."""
    raw_text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
    stripped = raw_text.strip()
    if not stripped:
        return []
    if stripped.startswith("["):
        parsed = json.loads(stripped)
        if not isinstance(parsed, list):
            raise ValueError("Batch JSON root must be a list of fact objects")
        return [dict(item) for item in parsed]
    items: list[dict[str, Any]] = []
    for line in stripped.splitlines():
        if line.strip():
            items.append(dict(json.loads(line)))
    return items


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="appeal-router",
        description="Route appeal tracks and emit deterministic JSONL records with SHA-256 manifests.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_route = sub.add_parser("route", help="Route a single fact payload to JSONL/stdout.")
    src_group = p_route.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--input", help="Path to JSON fact object (or '-' for stdin).")
    src_group.add_argument("--json", help="Inline JSON fact object string.")
    p_route.add_argument("--case-id", default=None, help="Optional case identifier.")
    p_route.add_argument("--recorded-at", default=None, help="Optional ISO-8601 UTC timestamp.")
    p_route.add_argument("--ledger", type=Path, default=None, help="Optional JSONL output path.")
    p_route.add_argument("--append", action="store_true", help="Append to --ledger instead of overwriting.")
    p_route.add_argument("--manifest", type=Path, default=None, help="Optional MANIFEST.sha256 output path.")

    p_batch = sub.add_parser("batch", help="Route a JSON array or JSONL batch into an atomic JSONL ledger.")
    p_batch.add_argument("--input", required=True, help="Path to JSON array or JSONL file (or '-' for stdin).")
    p_batch.add_argument("--output", type=Path, required=True, help="Destination JSONL ledger path.")
    p_batch.add_argument("--recorded-at", default=None, help="Optional fixed ISO-8601 UTC timestamp.")
    p_batch.add_argument("--manifest", type=Path, default=None, help="Optional MANIFEST.sha256 output path.")

    p_verify = sub.add_parser("manifest-verify", help="Verify files against a MANIFEST.sha256 file.")
    p_verify.add_argument("--manifest", type=Path, required=True, help="Path to MANIFEST.sha256.")
    p_verify.add_argument("--base-dir", type=Path, default=None, help="Base directory for relative manifest paths.")

    return parser


def main(argv: list[str] | None = None) -> int:
    os.umask(0o077)
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "route":
        payload = json.loads(args.json) if args.json is not None else _load_json_input(args.input)
        if not isinstance(payload, Mapping):
            raise ValueError("Input JSON must be an object")
        case_id = args.case_id or payload.get("caseId")
        record = build_audit_record(payload, case_id=case_id, recorded_at=args.recorded_at)
        sys.stdout.write(serialize_jsonl_records([record]))
        if args.ledger is not None:
            write_jsonl_ledger(args.ledger, [record], append=args.append)
            if args.manifest is not None:
                write_sha256_manifest(args.manifest, [args.ledger], base_dir=args.manifest.parent)
        return 0

    if args.command == "batch":
        raw_items = _load_batch_inputs(args.input)
        records = [
            build_audit_record(item, case_id=item.get("caseId"), recorded_at=args.recorded_at)
            for item in raw_items
        ]
        write_jsonl_ledger(args.output, records, append=False)
        if args.manifest is not None:
            write_sha256_manifest(args.manifest, [args.output], base_dir=args.manifest.parent)
        sys.stdout.write(f"Wrote {len(records)} record(s) to {args.output}\n")
        return 0

    if args.command == "manifest-verify":
        ok, errors = verify_sha256_manifest(args.manifest, base_dir=args.base_dir)
        if ok:
            sys.stdout.write(f"OK: verified {args.manifest}\n")
            return 0
        for err in errors:
            sys.stderr.write(f"ERROR: {err}\n")
        return 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
