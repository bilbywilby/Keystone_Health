"""Command-line audit runner for the Keystone forensic audit engine.

Usage:
    PYTHONPATH=src python3 -m cli --fixture fixtures/expired_contract.json \
        --as-of 2026-12-14 --format md

Exit codes:
    0  audit completed with no HIGH findings
    1  audit completed with at least one HIGH finding
    2  usage, input or schema error
"""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from datetime import date
from pathlib import Path

from audit_engine import AuditConfig, AuditEngine, Severity
from schema import ClaimRecord, PiiKeyError, PiiSanitizer, SchemaError, load_key_from_env


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="keystone-audit",
        description="Run the PA medical-debt audit engine against one JSON fixture.",
    )
    parser.add_argument(
        "--fixture",
        required=True,
        type=Path,
        help="Path to a JSON claim record (raw PII is sanitized on load).",
    )
    parser.add_argument(
        "--as-of",
        required=True,
        help="Evaluation date in YYYY-MM-DD form (never the wall clock).",
    )
    parser.add_argument(
        "--format",
        choices=("md", "json"),
        default="md",
        help="Report format (default: md).",
    )
    return parser


def _sanitizer() -> PiiSanitizer:
    try:
        return PiiSanitizer.from_env()
    except PiiKeyError:
        print(
            "note: KEYSTONE_AUDIT_HMAC_KEY not set; using an ephemeral key "
            "(tokens will not join across runs).",
            file=sys.stderr,
        )
        return PiiSanitizer(secrets.token_bytes(32))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        as_of = date.fromisoformat(args.as_of)
    except ValueError:
        print(f"error: --as-of must be YYYY-MM-DD, got {args.as_of!r}", file=sys.stderr)
        return 2

    try:
        payload = json.loads(args.fixture.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read fixture {args.fixture}: {exc}", file=sys.stderr)
        return 2

    try:
        record = ClaimRecord.from_dict(payload, _sanitizer())
    except SchemaError as exc:
        print(f"error: invalid fixture: {exc}", file=sys.stderr)
        return 2

    report = AuditEngine(AuditConfig(as_of=as_of)).audit(record)
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    else:
        print(report.to_markdown(), end="")

    has_high = any(finding.severity is Severity.HIGH for finding in report.findings)
    return 1 if has_high else 0


if __name__ == "__main__":
    raise SystemExit(main())
