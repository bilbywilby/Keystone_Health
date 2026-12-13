#!/usr/bin/env python3
"""Cryptographic PII scrubbing and atomic JSONL audit-ledger emission.

Deterministic pseudonymization and durable ledger writes bridge raw claim/EOB
intake and public accountability marts without leaking PII or risking partial
writes:

* Domain-separated HMAC-SHA256 tokens over normalized values (>= 32-byte salt).
* Recursive scrubbing of dictionaries, lists, tuples, and dataclasses.
* Canonical JSON with exact ``Decimal`` string formatting.
* Atomic snapshot writes via mkstemp + flush + fsync + chmod 0600 + os.replace,
  plus append-only writes under an exclusive ``flock``.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import enum
import fcntl
import hashlib
import hmac
import json
import os
import stat
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from src.audit_types import AuditResult, AuditViolation

MIN_SALT_BYTES = 32
DEFAULT_FP_HEX_LEN = 16
MAX_FP_HEX_LEN = 64
DEFAULT_SALT_PATH = Path.home() / ".pa_audit_salt"

DEFAULT_SENSITIVE_FIELDS: frozenset[str] = frozenset(
    {
        "patient_id",
        "patient_name",
        "member_id",
        "subscriber_id",
        "ssn",
        "social_security_number",
        "dob",
        "date_of_birth",
        "birth_date",
        "mrn",
        "medical_record_number",
        "account_number",
        "address",
        "street_address",
        "phone",
        "email",
    }
)


def _normalize_salt(salt: bytes | str) -> bytes:
    if isinstance(salt, str):
        raw = salt.encode("utf-8")
    elif isinstance(salt, (bytes, bytearray, memoryview)):
        raw = bytes(salt)
    else:
        raise TypeError("Salt must be bytes, bytearray, memoryview, or str.")

    if len(raw) < MIN_SALT_BYTES:
        raise ValueError(
            f"HMAC salt must be at least {MIN_SALT_BYTES} bytes; got {len(raw)} bytes."
        )
    return raw


def load_or_create_salt(
    salt_path: str | Path = DEFAULT_SALT_PATH,
    env_var: str = "PA_AUDIT_HMAC_SALT",
    create_if_missing: bool = False,
) -> bytes:
    """Resolve an HMAC salt from environment, existing file, or newly generated 0600 file."""
    env_val = os.environ.get(env_var)
    if env_val is not None and env_val.strip():
        return _normalize_salt(env_val.strip())

    target = Path(salt_path)
    if target.is_symlink():
        raise ValueError(f"Refusing symlinked salt path: {target}")
    if target.exists():
        mode = stat.S_IMODE(target.stat().st_mode)
        if mode & 0o077:
            raise ValueError(
                f"Salt file {target} has mode {mode:04o}; require 0600 or stricter."
            )
        raw_bytes = target.read_bytes().strip()
        return _normalize_salt(raw_bytes)

    if not create_if_missing:
        raise FileNotFoundError(f"HMAC salt not found in {env_var} or at {target}.")

    parent = target.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(parent, 0o700)

    generated_hex = os.urandom(MIN_SALT_BYTES).hex().encode("ascii")
    fd, tmp_name = tempfile.mkstemp(prefix=".salt_", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, generated_hex + b"\n")
        os.fsync(fd)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        tmp_path.unlink(missing_ok=True)
        raise
    else:
        os.close(fd)

    os.replace(tmp_path, target)
    os.chmod(target, 0o600)
    return _normalize_salt(generated_hex)


class PIIScrubber:
    """Deterministic domain-separated HMAC-SHA256 scrubber for sensitive identifiers."""

    def __init__(
        self,
        salt: bytes | str,
        fp_len: int = DEFAULT_FP_HEX_LEN,
        sensitive_fields: Iterable[str] | None = None,
    ) -> None:
        self._salt: bytes = _normalize_salt(salt)
        if not (8 <= fp_len <= MAX_FP_HEX_LEN):
            raise ValueError(
                f"fp_len must be between 8 and {MAX_FP_HEX_LEN}; got {fp_len}."
            )
        self.fp_len: int = fp_len
        self.sensitive_fields: frozenset[str] = (
            frozenset(f.strip().lower() for f in sensitive_fields if f.strip())
            if sensitive_fields is not None
            else DEFAULT_SENSITIVE_FIELDS
        )

    def token(self, value: Any, domain: str = "identifier", prefix: str = "tok") -> str:
        """Return a deterministic domain-scoped HMAC-SHA256 token for a non-empty value."""
        if value is None:
            return ""
        normalized = str(value).strip()
        if not normalized:
            return ""
        clean_domain = domain.strip().lower() or "identifier"
        message = f"{clean_domain}\x00{normalized}".encode("utf-8")
        digest = hmac.new(self._salt, message, hashlib.sha256).hexdigest()[: self.fp_len]
        return f"{prefix}_{clean_domain}_{digest}"

    def scrub_value(self, value: Any, domain: str = "field") -> Any:
        """Recursively scrub dictionaries, lists, tuples, and dataclasses."""
        if value is None or isinstance(
            value, (bool, int, float, Decimal, dt.date, dt.datetime)
        ):
            return value
        if isinstance(value, enum.Enum):
            return value.value
        if isinstance(value, str):
            return self.token(value, domain=domain)
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            scrubbed_fields = {
                f.name: self.scrub_value(getattr(value, f.name), domain=f.name)
                for f in dataclasses.fields(value)
            }
            return scrubbed_fields
        if isinstance(value, dict):
            out: dict[str, Any] = {}
            for key, item in value.items():
                key_str = str(key)
                key_lower = key_str.lower()
                if key_lower in self.sensitive_fields:
                    out[key_str] = (
                        self.token(item, domain=key_lower) if item is not None else None
                    )
                else:
                    out[key_str] = self.scrub_value(item, domain=key_lower)
            return out
        if isinstance(value, list):
            return [self.scrub_value(item, domain=domain) for item in value]
        if isinstance(value, tuple):
            return [self.scrub_value(item, domain=domain) for item in value]
        return str(value)


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return format(obj, "f")
    if isinstance(obj, (dt.date, dt.datetime)):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable.")


def audit_result_to_ledger_record(
    result: AuditResult,
    scrubber: PIIScrubber | None = None,
    extra_metadata: dict[str, Any] | None = None,
    recorded_at: dt.datetime | None = None,
) -> dict[str, Any]:
    """Convert an AuditResult (and optional extra fields/PII) into a scrubbed ledger dict."""
    timestamp = recorded_at or dt.datetime.now(dt.timezone.utc)
    violations_payload = [
        {
            "rule_id": violation.rule_id,
            "citation": violation.citation,
            "severity": violation.severity,
            "message": violation.message,
        }
        if isinstance(violation, AuditViolation)
        else dict(violation)
        for violation in result.violations
    ]

    record: dict[str, Any] = {
        "recorded_at": timestamp.isoformat(),
        "claim_id": result.claim_id,
        "status": (
            result.status.value
            if isinstance(result.status, enum.Enum)
            else str(result.status)
        ),
        "fmv_amount": format(Decimal(str(result.fmv_amount)), "f"),
        "variance_ratio": format(Decimal(str(result.variance_ratio)), "f"),
        "variance_pct": format(Decimal(str(result.variance_pct)), "f"),
        "violation_count": len(violations_payload),
        "violations": violations_payload,
    }

    if extra_metadata:
        record["metadata"] = (
            scrubber.scrub_value(extra_metadata, domain="metadata")
            if scrubber is not None
            else extra_metadata
        )

    if scrubber is not None:
        # Scrub identifiers only; rule/citation/severity/message fields are
        # non-PII audit structure and must stay readable for review.
        record["claim_id"] = scrubber.token(result.claim_id, domain="claim_id")

    return record


def _fsync_directory(directory: Path) -> None:
    try:
        dir_fd = os.open(str(directory), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        os.close(dir_fd)


def _ledger_lines(
    results: Iterable[AuditResult],
    scrubber: PIIScrubber | None,
    metadata_by_claim_id: dict[str, dict[str, Any]] | None,
    recorded_at: dt.datetime | None,
) -> list[str]:
    meta_map = metadata_by_claim_id or {}
    lines: list[str] = []
    for item in results:
        payload = audit_result_to_ledger_record(
            item,
            scrubber=scrubber,
            extra_metadata=meta_map.get(item.claim_id),
            recorded_at=recorded_at,
        )
        lines.append(
            json.dumps(
                payload,
                default=_json_default,
                separators=(",", ":"),
                sort_keys=True,
            )
            + "\n"
        )
    return lines


def write_audit_ledger_jsonl(
    output_path: str | Path,
    results: Iterable[AuditResult],
    scrubber: PIIScrubber | None = None,
    metadata_by_claim_id: dict[str, dict[str, Any]] | None = None,
    recorded_at: dt.datetime | None = None,
) -> Path:
    """Atomically write a complete JSONL ledger with 0700 dir and 0600 file modes."""
    target = Path(output_path)
    parent = target.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(parent, 0o700)

    lines = _ledger_lines(results, scrubber, metadata_by_claim_id, recorded_at)

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(parent),
    )
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)  # 0600
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            for line in lines:
                handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    os.replace(tmp_path, target)
    os.chmod(target, stat.S_IRUSR | stat.S_IWUSR)  # 0600
    _fsync_directory(parent)
    return target


def append_audit_ledger_jsonl(
    output_path: str | Path,
    results: Iterable[AuditResult],
    scrubber: PIIScrubber | None = None,
    metadata_by_claim_id: dict[str, dict[str, Any]] | None = None,
    recorded_at: dt.datetime | None = None,
) -> Path:
    """Append JSONL records under an exclusive flock, then fsync file and directory."""
    target = Path(output_path)
    parent = target.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(parent, 0o700)

    data = "".join(
        _ledger_lines(results, scrubber, metadata_by_claim_id, recorded_at)
    ).encode("utf-8")

    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)  # 0600
        fcntl.flock(fd, fcntl.LOCK_EX)
        written = 0
        while written < len(data):
            written += os.write(fd, data[written:])
        os.fsync(fd)
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass
        os.close(fd)

    os.chmod(target, stat.S_IRUSR | stat.S_IWUSR)  # 0600
    _fsync_directory(parent)
    return target
