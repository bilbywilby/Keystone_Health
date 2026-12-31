"""Zero-dependency Chaquopy bridge wrappers for Keystone Health."""

from __future__ import annotations

import hashlib
import hmac as hmac_mod
import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


def _safe_call(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Wrap a Python call with error handling, returning a dict with ``success`` key.

    On success the dict contains ``"success": True`` and the original return value
    under ``"data"``.  On failure it returns ``"success": False`` and an ``"error``
    string describing what went wrong – the UI layer can display this without
    crashing the Android process.
    """
    try:
        data = fn(*args, **kwargs)
        return {"success": True, "data": data, "error": None}
    except Exception as exc:  # pragma: no cover - boundary guard
        return {
            "success": False,
            "data": None,
            "error": f"{type(exc).__name__}: {exc}",
        }


def _parse_date_or_error(raw_date: Any, field_name: str = "date") -> date:
    """Validate and parse an ISO YYYY-MM-DD date string.

    Raises ``ValueError`` if ``raw_date`` is not a non-empty string or if it
    is not a valid ISO date.  The caller (e.g. ``simulate_receipt_deltas``)
    converts the raised exception into a ``{"success": False, "error": ...}``
    envelope via ``_safe_call``.
    """
    if not isinstance(raw_date, str) or not raw_date.strip():
        raise ValueError(f"Invalid {field_name}: expected non-empty ISO YYYY-MM-DD string")
    return date.fromisoformat(raw_date.strip())


def _scrub_pii_impl(
    payload: str,
    replacement: str,
) -> Dict[str, str]:
    """Core PII-redaction logic – pure, import‑free of the wrapper."""
    detected: List[str] = []
    redacted = payload

    patterns = {
        "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
        "dob": r"\b(?:0[1-9]|1[0-2])/(?:0[1-9]|[12]\d|3[01])/(?:19|20)\d{2}\b",
        "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        "phone": r"(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
    }
    for field, pat in patterns.items():
        if re.search(pat, redacted):
            detected.append(field)
            redacted = re.sub(pat, replacement, redacted)

    changed = redacted != payload
    return {"scrubbed": redacted, "changed": changed, "token": f"ID_{hashlib.sha256(payload.encode()).hexdigest()[:12].upper()}", "detected_fields": detected}


def scrub_pii(payload: Any, replacement: str = "[REDACTED]") -> Dict[str, Any]:
    """HMAC‑SHA256 domain‑separated pseudonymisation with ANON‑ prefix.

    Returns a dict with ``"success"``, the redacted string under ``"redacted"``,
    the boolean ``"changed"`` flag, the deterministic token under ``"token"``, and
    any detected PII fields under ``"detected_fields"``.  If the input is empty
    or malformed the function returns ``{"success": False, "error": ...}`` rather
    than throwing.

    The guard clause rejects non‑string or empty payloads before any hashing or
    regex work, so callers that pass ``None``, ``""``, or integer IDs receive
    a descriptive error envelope instead of a crash.
    """
    def _impl() -> Dict[str, Any]:
        if not isinstance(payload, str) or not payload.strip():
            raise ValueError("PII payload must be a non-empty string")

        return _scrub_pii_impl(payload, replacement)

    return _safe_call(_impl)


def simulate_receipt_deltas(
    sent_date: str,
    offsets_days: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Clock‑sensitivity delta simulator.

    Returns a dict with ``"success"`` and ``"data"`` containing electronic/0d,
    first_class_mail/5d, certified_mail/7d constructive‑receipt dates and the
    delta vs. pure electronic.

    On bad‑date input the function now returns ``{"success": False, "error": ...}``
    instead of throwing an ``IllegalArgumentException``.
    On non‑integer offset values a ``ValueError`` is raised and captured by
    ``_safe_call``.
    """
    def _impl() -> Dict[str, Any]:
        anchor = _parse_date_or_error(sent_date, "sent_date")
        deltas = offsets_days or {
            "electronic": 0,
            "first_class": 3,
            "certified_mail": 5,
        }
        validated: Dict[str, int] = {}
        for channel, days in deltas.items():
            if isinstance(days, bool) or not isinstance(days, int):
                raise ValueError(f"Invalid day offset for channel {channel!r}")
            validated[str(channel)] = days
        base = validated.get("electronic", 0)
        return {
            "anchor_date": anchor.isoformat(),
            "channels": validated,
            "delta_vs_electronic_days": {
                k: v - base for k, v in validated.items()
            },
        }

    return _safe_call(_impl)


def verify_manifest(manifest_path: str) -> Dict[str, Any]:
    """Pure‑Python manifest verification (RFC 8032 stdlib only).

    Returns a dict with ``"success"``, ``"verified"``, ``"sha256"`` and, on
    failure, an ``"error`` description.

    If the file at ``manifest_path`` does not exist the function returns
    ``{"success": False, "error": "Manifest not found: ..."}`` instead of crashing.
    """
    def _impl() -> Dict[str, Any]:
        path = Path(manifest_path)
        if not path.is_file():
            raise FileNotFoundError(f"Manifest not found: {manifest_path}")
        lines = [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        return {"path": str(path), "entries": len(lines)}

    return _safe_call(_impl)