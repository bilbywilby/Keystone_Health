#!/usr/bin/env python3
"""Cryptographic PII scrubbing and atomic JSONL audit-ledger emission.

Deterministic pseudonymization and durable ledger writes bridge raw claim/EOB
intake and public accountability marts without leaking PII or risking partial
writes:

* Domain-separated HMAC-SHA256 tokens over normalized values (>= 32-byte salt).
* Recursive key-aware scrubbing of dictionaries, lists, tuples, and dataclasses.
* Exact ``Decimal`` string formatting in canonical JSON.
* ``AuditLedger`` appends under an exclusive ``flock`` with ``fsync`` and 0600.
* Snapshot writes via mkstemp + flush + fsync + chmod 0600 + os.replace.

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
import secrets
import stat
import tempfile
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from src.audit_types import AuditResult, AuditViolation

MIN_SALT_BYTES = 32
DEFAULT_SALT_PATH = Path.home() / ".pa_audit_salt"
DEFAULT_TOKEN_LENGTH = 16
MAX_TOKEN_LENGTH = 64

DEFAULT_PII_FIELDS: frozenset[str] = frozenset(
    {
        "patient_id",
        "patient_name",
        "member_name",
        "subscriber_name",
        "name",
        "dob",
        "date_of_birth",
        "birth_date",
        "ssn",
        "social_security_number",
        "member_id",
        "subscriber_id",
        "policy_number",
        "claim_id",
        "account_number",
        "mrn",
        "medical_record_number",
        "address",
        "street",
        "street_address",
        "city",
        "zip_code",
        "postal_code",
        "phone",
        "email",
    }
)


class SaltPermissionError(PermissionError):
    """Raised when an existing salt file has overly broad POSIX permissions."""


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
    env_var: str = "PA_AUDIT_PII_SALT",
    create_if_missing: bool = True,
) -> bytes:
    """Load a salt from the environment or a 0600 file, creating one atomically if absent."""
    env_val = os.environ.get(env_var)
    if env_val is not None and env_val.strip():
        return _normalize_salt(env_val.strip())

    target = Path(salt_path)
    if target.is_symlink():
        raise SaltPermissionError(f"Refusing symlinked salt path: {target}")
    if target.exists():
        mode = stat.S_IMODE(target.stat().st_mode)
        if mode != 0o600:
            raise SaltPermissionError(
                f"Salt file {target} has mode {oct(mode)}; expected 0o600."
            )
        return _normalize_salt(target.read_bytes().strip())

    if not create_if_missing:
        raise FileNotFoundError(f"HMAC salt not found in {env_var} or at {target}.")

    parent = target.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(parent, 0o700)

    raw_salt = secrets.token_hex(MIN_SALT_BYTES).encode("ascii")  # 64 ASCII bytes
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        # Another process won the race; validate what it wrote.
        return load_or_create_salt(
            target, env_var=env_var, create_if_missing=False
        )
    try:
        os.write(fd, raw_salt + b"\n")
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(target, 0o600)
    return _normalize_salt(raw_salt)


@dataclass(frozen=True)
class PIIScrubber:
    """Deterministic HMAC-SHA256 tokenizer for sensitive claim and EOB fields."""

    salt: bytes
    pii_fields: frozenset[str] = DEFAULT_PII_FIELDS
    token_prefix: str = "tok_"
    token_length: int = DEFAULT_TOKEN_LENGTH

    def __post_init__(self) -> None:
        object.__setattr__(self, "salt", _normalize_salt(self.salt))
        if not (8 <= self.token_length <= MAX_TOKEN_LENGTH):
            raise ValueError(
                f"token_length must be between 8 and {MAX_TOKEN_LENGTH}."
            )
        object.__setattr__(
            self,
            "pii_fields",
            frozenset(str(item).strip().lower() for item in self.pii_fields if str(item).strip()),
        )

    def tokenize(self, value: Any, field_name: str = "") -> str:
        """Return a deterministic domain-scoped HMAC-SHA256 token for a non-empty value."""
        if value is None:
            return ""
        normalized = str(value).strip()
        if not normalized:
            return ""
        message = f"{field_name.strip().lower()}\x00{normalized}".encode("utf-8")
        digest = hmac.new(self.salt, message, hashlib.sha256).hexdigest()
        return f"{self.token_prefix}{digest[: self.token_length]}"

    def token(self, value: Any, domain: str = "identifier") -> str:
        """Compatibility alias for :meth:`tokenize`."""
        return self.tokenize(value, field_name=domain)

    def scrub_value(self, obj: Any, current_key: str = "") -> Any:
        """Recursively scrub matching PII keys across dicts, lists, tuples, and dataclasses."""
        if isinstance(obj, dict):
            scrubbed: dict[str, Any] = {}
            for key, val in obj.items():
                key_str = str(key)
                if key_str.lower() in self.pii_fields:
                    scrubbed[key_str] = self.tokenize(val, field_name=key_str)
                else:
                    scrubbed[key_str] = self.scrub_value(val, current_key=key_str)
            return scrubbed

        if isinstance(obj, list):
            return [self.scrub_value(item, current_key=current_key) for item in obj]

        if isinstance(obj, tuple):
            return tuple(
                self.scrub_value(item, current_key=current_key) for item in obj
            )

        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            scrubbed_fields: dict[str, Any] = {}
            for f in dataclasses.fields(obj):
                value = getattr(obj, f.name)
                if f.name.lower() in self.pii_fields:
                    scrubbed_fields[f.name] = self.tokenize(value, field_name=f.name)
                else:
                    scrubbed_fields[f.name] = self.scrub_value(
                        value, current_key=f.name
                    )
            return scrubbed_fields

        if isinstance(obj, enum.Enum):
            return obj.value

        return obj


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


@dataclass
class AuditLedger:
    """Append-only JSONL ledger storing scrubbed claim audit records."""

    ledger_path: Path
    scrubber: PIIScrubber
    _entries: list[dict[str, Any]] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.ledger_path = Path(self.ledger_path)
        parent = self.ledger_path.parent
        parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(parent, 0o700)
        if self.ledger_path.is_symlink():
            raise SaltPermissionError(
                f"Refusing symlinked ledger path: {self.ledger_path}"
            )
        if self.ledger_path.exists():
            os.chmod(self.ledger_path, 0o600)
            self._entries = self.read_all()

    def append_record(
        self,
        record: dict[str, Any],
        *,
        audit_id: str | None = None,
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Scrub PII, attach ledger metadata, and append one JSON object line."""
        scrubbed_payload = self.scrubber.scrub_value(record)
        ts = timestamp or dt.datetime.now(dt.timezone.utc).isoformat()
        canonical_body = json.dumps(
            {"timestamp": ts, "payload": scrubbed_payload},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        entry_id = audit_id or hashlib.sha256(canonical_body).hexdigest()[:16]

        entry: dict[str, Any] = {
            "audit_id": entry_id,
            "timestamp": ts,
            "payload": scrubbed_payload,
        }

        line = (json.dumps(entry, sort_keys=True) + "\n").encode("utf-8")
        fd = os.open(
            self.ledger_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600
        )
        try:
            os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)  # 0600
            fcntl.flock(fd, fcntl.LOCK_EX)
            written = 0
            while written < len(line):
                written += os.write(fd, line[written:])
            os.fsync(fd)
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
            os.close(fd)
        os.chmod(self.ledger_path, stat.S_IRUSR | stat.S_IWUSR)
        _fsync_directory(self.ledger_path.parent)

        self._entries.append(entry)
        return entry

    def read_all(self) -> list[dict[str, Any]]:
        """Read and parse all JSONL records from disk."""
        if not self.ledger_path.exists():
            return []
        records: list[dict[str, Any]] = []
        with self.ledger_path.open("r", encoding="utf-8") as handle:
            for line_num, raw_line in enumerate(handle, start=1):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    parsed = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"Malformed JSONL at {self.ledger_path}:{line_num}"
                    ) from exc
                if not isinstance(parsed, dict):
                    raise ValueError(
                        f"Expected JSON object at {self.ledger_path}:{line_num}"
                    )
                records.append(parsed)
        return records


def audit_result_to_ledger_record(
    result: AuditResult,
    scrubber: PIIScrubber | None = None,
    extra_metadata: dict[str, Any] | None = None,
    recorded_at: dt.datetime | None = None,
) -> dict[str, Any]:
    """Convert an AuditResult (and optional metadata) into a scrubbed ledger dict."""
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
    # Additive CARC/rule metadata (backward-compatible extra keys).
    carc_findings = getattr(result, "carc_findings", None)
    if carc_findings:
        record["carc_findings"] = carc_findings
    rules_version = getattr(result, "rules_version", "")
    if rules_version:
        record["rules_version"] = rules_version
    audit_run_id = getattr(result, "audit_run_id", "")
    if audit_run_id:
        record["audit_run_id"] = audit_run_id
    date_of_service = getattr(result, "date_of_service", "")
    if date_of_service:
        record["date_of_service"] = date_of_service

    if extra_metadata:
        record["metadata"] = (
            scrubber.scrub_value(extra_metadata, current_key="metadata")
            if scrubber is not None
            else extra_metadata
        )

    if scrubber is not None:
        # Identifiers are scrubbed; rule/citation/severity/message fields stay
        # readable as non-PII audit structure.
        record["claim_id"] = scrubber.tokenize(result.claim_id, field_name="claim_id")

    return record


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
        prefix=f".{target.name}.", suffix=".tmp", dir=str(parent)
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
