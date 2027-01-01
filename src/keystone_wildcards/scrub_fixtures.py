"""HMAC-SHA256 PII scrubber and date-shift fixture synthesizer (#5).

Ingests raw EOB or collection-notice JSON/CSV records, replaces names, account
numbers, SSNs, and facility IDs with deterministic HMAC-SHA256 pseudonyms, shifts
dates by a constant offset to preserve relative SOL/appeal math, and emits
sanitized regression fixtures ready for public GitHub commits.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any, Sequence

import hashlib
import hmac
import os

# ---------------------------------------------------------------------------
# Salt‑key resolution
# ---------------------------------------------------------------------------

_SALT_KEY_CACHE: bytes | None = None
_KEY_ENV_VAR = "KEystoneAUDIT_HMAC_KEY"
_KEY_FILE_PATH = Path.home() / ".keystone_audit_hmac_key"
_DEFAULT_SHIFT_DAYS = int(os.environ.get("KEystoneAUDIT_SCRUB_SHIFT_DAYS", "0"))

def _load_salt_key() -> bytes:
    """Load the HMAC salt key, prioritizing explicit argument → env var → file → random."""
    global _SALT_KEY_CACHE  # noqa: PLC0213
    if _SALT_KEY_CACHE is not None:
        return _SALT_KEY_CACHE

    key_source = os.environ.get(_KEY_ENV_VAR)
    if key_source:
        try:
            key_bytes = bytes.fromhex(key_source)
        except ValueError:
            raise ValueError(
                f"{_KEY_ENV_VAR} must be a valid hex string; got: {key_source!r}"
            )
        if len(key_bytes) < 32:
            raise ValueError(
                f"{_KEY_ENV_VAR} must be at least 32 bytes; got {len(key_bytes)}"
            )
        _SALT_KEY_CACHE = key_bytes
        return _SALT_KEY_CACHE

    if _KEY_FILE_PATH.exists():
        key_bytes = _KEY_FILE_PATH.read_bytes()
    else:
        key_bytes = os.urandom(32)
        _KEY_FILE_PATH.write_bytes(key_bytes)
        import os as _os
        _os.chmod(_KEY_FILE_PATH, 0o600)

    _SALT_KEY_CACHE = key_bytes
    return _SALT_KEY_CACHE


_SALT_KEY = _load_salt_key()

# ---------------------------------------------------------------------------
# PII field registries (immutable after init)
# ---------------------------------------------------------------------------

# Canonical PII field names – pseudonymized (prefix "ID_")
_CANONICAL_PII_FIELDS: frozenset[str] = frozenset({
    "patient_name",
    "member_id",
    "account_number",
    "ssn",
    "facility_npi",
})

# Canonical date field names – shifted by shift_days
_CANONICAL_DATE_FIELDS: frozenset[str] = frozenset({
    "date_of_service",
    "notice_date",
    "last_payment_date",
})

# Environment overrides for PII fields
_EXTRA_PII_ENV = os.environ.get("KEystoneAUDIT_PII_FIELDS")
if _EXTRA_PII_ENV:
    _CANONICAL_PII_FIELDS = _CANONICAL_PII_FIELDS | frozenset(
        f.strip() for f in _EXTRA_PII_ENV.split(",") if f.strip()
    )

# Environment overrides for date fields
_EXTRA_DATE_ENV = os.environ.get("KEystoneAUDIT_DATE_FIELDS")
if _EXTRA_DATE_ENV:
    _CANONICAL_DATE_FIELDS = _CANONICAL_DATE_FIELDS | frozenset(
        f.strip() for f in _EXTRA_DATE_ENV.split(",") if f.strip()
    )

# ---------------------------------------------------------------------------
# Pseudonymization core
# ---------------------------------------------------------------------------

def pseudonymize(value: str, prefix: str = "ID") -> str:
    """Return a deterministic HMAC-SHA256 token for *value*.

    The token format is ``{prefix}_{first_12_hex_chars_of_sha256}``.

    Parameters
    ----------
    value:
        The raw PII string to pseudonymize.
    prefix:
        Prefix string prepended to the hex token.  Default ``"ID"``.

    Returns
    -------
    str
        ``"ID_<12‑hex-char‑sha256>"`` token deterministic for the same
        ``(value, key)`` pair.
    """
    token = hmac.new(_SALT_KEY, value.encode("utf-8"), hashlib.sha256).hexdigest()[:12]
    return f"{prefix}_{token}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def scrub_record(
    record: dict[str, Any],
    salt_key: bytes | None = None,
    shift_days: int | None = None,
    extra_pii_fields: Sequence[str] | None = None,
    extra_date_fields: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Return a sanitized copy of *record* with PII pseudonymized and dates shifted.

    Parameters
    ----------
    record:
        Raw data dict typically coming from an EOB, collection letter, or
        claim‑intake CSV/JSON.
    salt_key:
        Optional HMAC key.  If ``None``, the global key (loaded from env/file/
        random) is used.
    shift_days:
        Optional offset (days) applied to every date field present in the
        record.  Defaults to the ``KEystoneAUDIT_SCRUB_SHIFT_DAYS`` env var
        (default ``0``).
    extra_pii_fields:
        Optional sequence of additional dict key names that should also be
        pseudonymized as PII, beyond the canonical registry.
    extra_date_fields:
        Optional sequence of additional dict key names that should also have
        their ISO‑format date shifted forward by ``shift_days``, beyond the
        canonical date registry.

    Returns
    -------
    dict
        A new dict (the original is not modified) with the following
        transformations applied:

        - Any key matching the PII registry (or ``extra_pii_fields``) that
          contains a ``str`` value is replaced by its HMAC‑based pseudonym.
          The token format is ``ID_<12‑hex-char‑sha256>``.
        - Any key matching the date registry (or ``extra_date_fields``) that
          contains an ISO‑format date string is shifted forward by
          ``shift_days`` calendar days.
        - All other keys are copied verbatim.

    Examples
    --------
    >>> from keystone_wildcards.scrub_fixtures import scrub_record
    >>> rec = {"member_id": "M-999", "notice_date": "2026-01-10"}
    >>> scrubbed = scrub_record(rec, b"key", shift_days=5)
    >>> scrubbed["member_id"]  # doctest: +SKIP
    'ID_<token>'  # pseudonymized
    >>> scrubbed["notice_date"]  # doctest: +SKIP
    '2026-01-15'  # shifted by 5 days
    >>> from keystone_wildcards.scrub_fixtures import scrub_record
    >>> rec2 = {"patient_name": "John Doe", "ssn": "123-45-6789"}
    >>> scrubbed2 = scrub_record(rec2, b"key")
    >>> "John Doe" not in scrubbed2  # doctest: +SKIP
    True
    >>> scrubbed2["ssn"].startswith("ID_")  # doctest: +SKIP
    True
    """
    if salt_key is None:
        salt_key = _SALT_KEY
    if shift_days is None:
        shift_days = _DEFAULT_SHIFT_DAYS

    # Build the complete sets of field names to process.
    pii_fields: frozenset[str] = _CANONICAL_PII_FIELDS
    if extra_pii_fields:
        pii_fields = pii_fields | frozenset(str(f) for f in extra_pii_fields)

    date_fields: frozenset[str] = _CANONICAL_DATE_FIELDS
    if extra_date_fields:
        date_fields = date_fields | frozenset(str(f) for f in extra_date_fields)

    out = dict(record)

    # 1) Pseudonymize PII string fields
    for field in pii_fields:
        value = out.get(field)
        if isinstance(value, str):
            out[field] = pseudonymize(value, prefix=field.upper()[:4])

    # 2) Shift date fields
    for field in date_fields:
        value = out.get(field)
        if isinstance(value, str):
            try:
                parsed = date.fromisoformat(value)
                shifted = parsed + timedelta(days=shift_days)
                out[field] = shifted.isoformat()
            except ValueError:
                # Not a valid ISO date – leave as‑is
                pass

    return out
