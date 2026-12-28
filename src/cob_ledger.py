"""JSONL + SHA-256 hash-chain helpers for COB reconciliation violations (stdlib-only).

Notes:
- Identifiers can be pseudonymized with a keyed HMAC-SHA256 digest (requires a salt).
  This is NOT the same as deletion/redaction; keep salts secret and minimize data.
- contract_status defaults to UNVERIFIED_CONTRACT_TERM to avoid overclaiming.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterable

from src.cob_reconcile import InvariantViolation


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scrub_identifier(raw_id: str, salt: bytes) -> str:
    """Deterministic keyed digest for identifiers (pseudonymization, not deletion)."""
    digest = hmac.new(salt, raw_id.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"hmac_{digest[:16]}"


def violation_record(
    violation: InvariantViolation,
    *,
    prev_hash: str = "0" * 64,
    salt: bytes | None = None,
    contract_status: str = "UNVERIFIED_CONTRACT_TERM",
) -> dict[str, Any]:
    payload = asdict(violation)
    if salt is not None:
        payload["claim_id"] = scrub_identifier(str(payload.get("claim_id", "")), salt)
    payload["contract_status"] = contract_status
    payload["prev_hash"] = prev_hash
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    payload["record_hash"] = _sha256_hex(canonical)
    return payload


def _atomic_write_text(path: str | os.PathLike[str], text: str, *, mode: int = 0o600) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=".tmp_cob_ledger_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, str(target))
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def write_violations_jsonl(
    violations: Iterable[InvariantViolation],
    path: str,
    *,
    prev_hash: str = "0" * 64,
    salt: bytes | None = None,
    contract_status: str = "UNVERIFIED_CONTRACT_TERM",
) -> str:
    """Atomically write JSONL records (mkstemp+fsync+0600+replace). Returns final hash."""
    chain = prev_hash
    lines = []
    for v in violations:
        rec = violation_record(v, prev_hash=chain, salt=salt, contract_status=contract_status)
        chain = rec["record_hash"]
        lines.append(json.dumps(rec, sort_keys=True, ensure_ascii=False))
    _atomic_write_text(path, "".join(line + "\n" for line in lines))
    return chain


def verify_chain(records: list[dict[str, Any]], *, genesis_hash: str = "0" * 64) -> bool:
    """Verify prev_hash linkage and record_hash integrity."""
    prev = genesis_hash
    for rec in records:
        expected_prev = rec.get("prev_hash")
        if not isinstance(expected_prev, str) or not hmac.compare_digest(expected_prev, prev):
            return False
        check = dict(rec)
        record_hash = check.pop("record_hash", None)
        if not isinstance(record_hash, str):
            return False
        canonical = json.dumps(check, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if not hmac.compare_digest(record_hash, _sha256_hex(canonical)):
            return False
        prev = record_hash
    return True
