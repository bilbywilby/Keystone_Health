#!/usr/bin/env python3
"""Deterministic advocacy letter generation from Keystone Health audit findings.

The module turns a validated :class:`LetterContext` into a plain-text advocacy
letter or a machine-readable payload.  It is deliberately small and pure:

* Python 3.12 standard library only, no network access, no telemetry.
* Amounts are ``Decimal`` values quantized to cents with ``ROUND_HALF_UP``;
  no binary floating-point arithmetic is used for money.
* Rendering is byte-for-byte deterministic for identical inputs.  There are
  no wall-clock timestamps, random identifiers, or environment lookups.
* Free text (recipient name and summary notes) passes through an optional
  redaction callable before it is rendered.  ``case_id`` is treated as an
  already-pseudonymous ledger reference and is not redacted.
* Error messages name the offending field but never echo its value, so a
  malformed record cannot leak PII into logs.

CLI usage::

    python3 -m src.advocacy_v1_letter_gen --input context.json
    python3 -m src.advocacy_v1_letter_gen --input context.json --payload
    python3 -m src.advocacy_v1_letter_gen --input context.json --output letter.txt

This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

_CENT = Decimal("0.01")
_ZERO = Decimal("0.00")
DISCLAIMER = "Informational audit summary only; not legal advice."


class AdvocacyLetterError(ValueError):
    """Raised when advocacy letter inputs fail validation."""


def _to_decimal(value: Decimal | int | float | str, field_name: str) -> Decimal:
    """Coerce a non-negative, finite amount to a two-decimal Decimal."""
    if isinstance(value, bool):
        raise AdvocacyLetterError(f"Invalid boolean for {field_name}")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise AdvocacyLetterError(f"Invalid decimal for {field_name}") from exc
    if not dec.is_finite() or dec < _ZERO:
        raise AdvocacyLetterError(f"Out-of-range decimal for {field_name}")
    return dec.quantize(_CENT, rounding=ROUND_HALF_UP)


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AdvocacyLetterError(f"{field_name} is required")
    return value.strip()


def _normalize_citations(values: Sequence[str]) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise AdvocacyLetterError("statute_citations must be a sequence of strings")
    normalized: list[str] = []
    for item in values:
        if not isinstance(item, str) or not item.strip():
            raise AdvocacyLetterError(
                "statute_citations entries must be non-empty strings"
            )
        citation = item.strip()
        if citation not in normalized:
            normalized.append(citation)
    return tuple(normalized)


def _resolve_redactor(
    redact: Callable[[str], str] | None,
) -> Callable[[str], str]:
    """Return a total ``str -> str`` redactor or an identity function."""
    if redact is None:
        return lambda text: text
    if not callable(redact):
        raise AdvocacyLetterError("redact must be callable")

    def _apply(text: str) -> str:
        result = redact(text)
        if not isinstance(result, str):
            raise AdvocacyLetterError("redact must return a string")
        return result

    return _apply


@dataclass(frozen=True)
class LetterContext:
    """Validated, normalized inputs for one advocacy letter."""

    case_id: str
    recipient_name: str
    date_of_service: date
    billed_amount: Decimal
    allowed_or_paid_amount: Decimal
    statute_citations: tuple[str, ...] = field(default_factory=tuple)
    summary_notes: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "case_id", _require_text(self.case_id, "case_id"))
        object.__setattr__(
            self,
            "recipient_name",
            _require_text(self.recipient_name, "recipient_name"),
        )
        if isinstance(self.date_of_service, datetime) or not isinstance(
            self.date_of_service, date
        ):
            raise AdvocacyLetterError("date_of_service must be a date")
        object.__setattr__(
            self,
            "billed_amount",
            _to_decimal(self.billed_amount, "billed_amount"),
        )
        object.__setattr__(
            self,
            "allowed_or_paid_amount",
            _to_decimal(self.allowed_or_paid_amount, "allowed_or_paid_amount"),
        )
        object.__setattr__(
            self,
            "statute_citations",
            _normalize_citations(self.statute_citations),
        )
        if not isinstance(self.summary_notes, str):
            raise AdvocacyLetterError("summary_notes must be a string")
        object.__setattr__(self, "summary_notes", self.summary_notes.strip())

    @property
    def variance_amount(self) -> Decimal:
        """Billed minus allowed/paid, quantized to cents (signed)."""
        return (self.billed_amount - self.allowed_or_paid_amount).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )


def render_advocacy_letter(
    ctx: LetterContext,
    *,
    redact: Callable[[str], str] | None = None,
) -> str:
    """Render a deterministic plain-text advocacy letter for ``ctx``."""
    if not isinstance(ctx, LetterContext):
        raise AdvocacyLetterError("ctx must be a LetterContext")
    scrub = _resolve_redactor(redact)
    recipient = scrub(ctx.recipient_name)
    notes = scrub(ctx.summary_notes) if ctx.summary_notes else "None provided."
    citations = ", ".join(ctx.statute_citations) if ctx.statute_citations else "Unspecified"

    lines = [
        f"Case Reference: {ctx.case_id}",
        f"To: {recipient}",
        f"Date of Service: {ctx.date_of_service.isoformat()}",
        f"Billed Amount: ${ctx.billed_amount:.2f}",
        f"Allowed/Paid Amount: ${ctx.allowed_or_paid_amount:.2f}",
        f"Calculated Variance: ${ctx.variance_amount:.2f}",
        f"Statutory Citations: {citations}",
        f"Summary: {notes}",
        f"Note: {DISCLAIMER}",
    ]
    return "\n".join(lines) + "\n"


def build_letter_payload(
    ctx: LetterContext,
    *,
    sanitizer: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """Return the machine-readable counterpart of :func:`render_advocacy_letter`."""
    if not isinstance(ctx, LetterContext):
        raise AdvocacyLetterError("ctx must be a LetterContext")
    scrub = _resolve_redactor(sanitizer)
    return {
        "case_id": ctx.case_id,
        "recipient_name": scrub(ctx.recipient_name),
        "date_of_service": ctx.date_of_service.isoformat(),
        "billed_amount": f"{ctx.billed_amount:.2f}",
        "allowed_or_paid_amount": f"{ctx.allowed_or_paid_amount:.2f}",
        "variance_amount": f"{ctx.variance_amount:.2f}",
        "statute_citations": list(ctx.statute_citations),
        "summary_notes": scrub(ctx.summary_notes),
        "disclaimer": DISCLAIMER,
    }


_REQUIRED_FIELDS = frozenset(
    {
        "case_id",
        "recipient_name",
        "date_of_service",
        "billed_amount",
        "allowed_or_paid_amount",
    }
)
_OPTIONAL_FIELDS = frozenset({"statute_citations", "summary_notes"})
_ALLOWED_FIELDS = _REQUIRED_FIELDS | _OPTIONAL_FIELDS


def context_from_mapping(data: Mapping[str, Any]) -> LetterContext:
    """Build a :class:`LetterContext` from a decoded JSON object.

    Unknown fields are rejected rather than silently ignored, so a payload
    carrying raw PII under an unexpected key fails closed.
    """
    if not isinstance(data, Mapping):
        raise AdvocacyLetterError("input must be a JSON object")
    unknown = sorted(set(data) - _ALLOWED_FIELDS)
    if unknown:
        raise AdvocacyLetterError("unknown input field(s): " + ", ".join(unknown))
    missing = sorted(_REQUIRED_FIELDS - set(data))
    if missing:
        raise AdvocacyLetterError("missing input field(s): " + ", ".join(missing))

    raw_date = data["date_of_service"]
    if not isinstance(raw_date, str):
        raise AdvocacyLetterError(
            "date_of_service must be an ISO-8601 date (YYYY-MM-DD)"
        )
    try:
        parsed_date = date.fromisoformat(raw_date)
    except ValueError as exc:
        raise AdvocacyLetterError(
            "date_of_service must be an ISO-8601 date (YYYY-MM-DD)"
        ) from exc
    if parsed_date.isoformat() != raw_date:
        raise AdvocacyLetterError(
            "date_of_service must be an ISO-8601 date (YYYY-MM-DD)"
        )

    citations = data.get("statute_citations", ())
    if not isinstance(citations, Sequence) or isinstance(citations, (str, bytes)):
        raise AdvocacyLetterError("statute_citations must be a list of strings")

    return LetterContext(
        case_id=data["case_id"],
        recipient_name=data["recipient_name"],
        date_of_service=parsed_date,
        billed_amount=data["billed_amount"],
        allowed_or_paid_amount=data["allowed_or_paid_amount"],
        statute_citations=tuple(citations),
        summary_notes=data.get("summary_notes", ""),
    )


def _atomic_write_text(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` atomically with POSIX 0600 permissions."""
    if path.is_symlink():
        raise AdvocacyLetterError("output path must not be a symlink")
    parent = path.parent
    os.makedirs(parent, mode=0o700, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".advocacy-", dir=str(parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render a deterministic advocacy letter from a JSON context."
    )
    parser.add_argument(
        "--input",
        "-i",
        type=Path,
        help="JSON context file (default: standard input)",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        help="write output atomically here (0600) instead of standard output",
    )
    parser.add_argument(
        "--payload",
        action="store_true",
        help="emit the machine-readable payload instead of the letter text",
    )
    args = parser.parse_args(argv)

    try:
        if args.input is None:
            data = json.load(sys.stdin)
        else:
            with args.input.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        ctx = context_from_mapping(data)
        if args.payload:
            text = json.dumps(build_letter_payload(ctx), indent=2, sort_keys=True) + "\n"
        else:
            text = render_advocacy_letter(ctx)
        if args.output is None:
            sys.stdout.write(text)
        else:
            _atomic_write_text(args.output, text)
    except (AdvocacyLetterError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
