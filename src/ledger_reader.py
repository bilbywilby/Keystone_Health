#!/usr/bin/env python3
"""Streaming JSONL audit-ledger reader with exact Decimal and column validation.

Reads line by line so memory stays bounded for large ledgers.  Each non-empty
line must be a JSON object with the required ledger columns, non-empty string
identifiers/status, a non-negative integer violation count, finite Decimal
amounts, and structured violation entries.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable, Iterator, Sequence

REQUIRED_LEDGER_COLUMNS: frozenset[str] = frozenset(
    {
        "recorded_at",
        "claim_id",
        "status",
        "fmv_amount",
        "variance_ratio",
        "variance_pct",
        "violation_count",
        "violations",
    }
)

REQUIRED_VIOLATION_FIELDS: frozenset[str] = frozenset(
    {
        "rule_id",
        "citation",
        "severity",
        "message",
    }
)

DECIMAL_LEDGER_FIELDS: tuple[str, ...] = (
    "fmv_amount",
    "variance_ratio",
    "variance_pct",
)


class LedgerValidationError(ValueError):
    """Raised when a JSONL ledger line fails schema, column, or Decimal validation."""


@dataclass(frozen=True)
class LedgerEntry:
    """Parsed and validated representation of a single JSONL audit ledger row."""

    line_number: int
    recorded_at: str
    claim_id: str
    status: str
    fmv_amount: Decimal
    variance_ratio: Decimal
    variance_pct: Decimal
    violation_count: int
    violations: list[dict[str, str]]
    metadata: dict[str, object] | None = None


def _parse_exact_decimal(
    raw_value: object, *, field_name: str, line_number: int
) -> Decimal:
    if raw_value is None or isinstance(raw_value, bool):
        raise LedgerValidationError(
            f"Line {line_number}: field '{field_name}' must be a numeric string or number."
        )
    if not isinstance(raw_value, (str, int, float, Decimal)):
        raise LedgerValidationError(
            f"Line {line_number}: unsupported type for Decimal field '{field_name}'."
        )

    text = str(raw_value).strip()
    if not text:
        raise LedgerValidationError(
            f"Line {line_number}: Decimal field '{field_name}' is empty."
        )

    try:
        parsed = Decimal(text)
    except InvalidOperation as exc:
        raise LedgerValidationError(
            f"Line {line_number}: invalid Decimal '{text}' in field '{field_name}'."
        ) from exc

    if not parsed.is_finite():
        raise LedgerValidationError(
            f"Line {line_number}: non-finite Decimal '{text}' in field '{field_name}'."
        )
    return parsed


def _parse_violations(
    raw_violations: object, line_number: int
) -> list[dict[str, str]]:
    if not isinstance(raw_violations, list):
        raise LedgerValidationError(
            f"Line {line_number}: field 'violations' must be a list."
        )

    normalized: list[dict[str, str]] = []
    for idx, item in enumerate(raw_violations):
        if not isinstance(item, dict):
            raise LedgerValidationError(
                f"Line {line_number}: violations[{idx}] must be an object."
            )
        missing_v = sorted(REQUIRED_VIOLATION_FIELDS - set(item.keys()))
        if missing_v:
            raise LedgerValidationError(
                f"Line {line_number}: violations[{idx}] missing required fields: "
                f"{', '.join(missing_v)}."
            )
        entry: dict[str, str] = {}
        for key in sorted(REQUIRED_VIOLATION_FIELDS):
            val = item[key]
            if not isinstance(val, str):
                raise LedgerValidationError(
                    f"Line {line_number}: violations[{idx}].{key} must be a string."
                )
            entry[key] = val
        normalized.append(entry)
    return normalized


def parse_ledger_line(raw_line: str, *, line_number: int = 1) -> LedgerEntry:
    """Parse and validate one JSONL line into a LedgerEntry with exact Decimals."""
    stripped = raw_line.strip()
    if not stripped:
        raise LedgerValidationError(f"Line {line_number}: empty JSONL line.")

    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise LedgerValidationError(
            f"Line {line_number}: invalid JSON ({exc.msg})."
        ) from exc

    if not isinstance(payload, dict):
        raise LedgerValidationError(
            f"Line {line_number}: expected a JSON object at top level."
        )

    missing_cols = sorted(REQUIRED_LEDGER_COLUMNS - set(payload.keys()))
    if missing_cols:
        raise LedgerValidationError(
            f"Line {line_number}: missing required ledger columns: "
            f"{', '.join(missing_cols)}."
        )

    recorded_at = payload["recorded_at"]
    if not isinstance(recorded_at, str) or not recorded_at.strip():
        raise LedgerValidationError(
            f"Line {line_number}: 'recorded_at' must be a non-empty string."
        )

    claim_id = payload["claim_id"]
    if not isinstance(claim_id, str) or not claim_id.strip():
        raise LedgerValidationError(
            f"Line {line_number}: 'claim_id' must be a non-empty string."
        )

    status = payload["status"]
    if not isinstance(status, str) or not status.strip():
        raise LedgerValidationError(
            f"Line {line_number}: 'status' must be a non-empty string."
        )

    violation_count = payload["violation_count"]
    if (
        isinstance(violation_count, bool)
        or not isinstance(violation_count, int)
        or violation_count < 0
    ):
        raise LedgerValidationError(
            f"Line {line_number}: 'violation_count' must be a non-negative integer."
        )

    fmv_amount = _parse_exact_decimal(
        payload["fmv_amount"], field_name="fmv_amount", line_number=line_number
    )
    variance_ratio = _parse_exact_decimal(
        payload["variance_ratio"], field_name="variance_ratio", line_number=line_number
    )
    variance_pct = _parse_exact_decimal(
        payload["variance_pct"], field_name="variance_pct", line_number=line_number
    )

    violations = _parse_violations(payload["violations"], line_number=line_number)

    metadata_raw = payload.get("metadata")
    metadata: dict[str, object] | None = None
    if metadata_raw is not None:
        if not isinstance(metadata_raw, dict):
            raise LedgerValidationError(
                f"Line {line_number}: optional 'metadata' field must be an object."
            )
        metadata = dict(metadata_raw)

    return LedgerEntry(
        line_number=line_number,
        recorded_at=recorded_at,
        claim_id=claim_id,
        status=status,
        fmv_amount=fmv_amount,
        variance_ratio=variance_ratio,
        variance_pct=variance_pct,
        violation_count=violation_count,
        violations=violations,
        metadata=metadata,
    )


def stream_ledger_lines(
    lines: Iterable[str],
    *,
    skip_blank_lines: bool = True,
) -> Iterator[LedgerEntry]:
    """Lazily yield validated LedgerEntry items from a line iterable."""
    for line_number, line in enumerate(lines, start=1):
        if skip_blank_lines and not line.strip():
            continue
        yield parse_ledger_line(line, line_number=line_number)


def stream_ledger_file(
    ledger_path: str | Path,
    *,
    encoding: str = "utf-8",
    skip_blank_lines: bool = True,
) -> Iterator[LedgerEntry]:
    """Stream validated LedgerEntry records from a JSONL file on disk."""
    path = Path(ledger_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"JSONL ledger file not found: {path}")

    with path.open("r", encoding=encoding, newline="") as handle:
        yield from stream_ledger_lines(handle, skip_blank_lines=skip_blank_lines)


def read_ledger_entries(
    ledger_path: str | Path,
    *,
    encoding: str = "utf-8",
    skip_blank_lines: bool = True,
) -> list[LedgerEntry]:
    """Materialize a list of validated LedgerEntry records from a JSONL file."""
    return list(
        stream_ledger_file(
            ledger_path,
            encoding=encoding,
            skip_blank_lines=skip_blank_lines,
        )
    )


def validate_ledger_columns_only(
    lines: Sequence[str] | Iterable[str],
) -> list[str]:
    """Return validation errors across lines without stopping on the first error."""
    errors: list[str] = []
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            parse_ledger_line(line, line_number=line_number)
        except LedgerValidationError as exc:
            errors.append(str(exc))
    return errors
