"""Selective-disclosure (pseudonymized) export for COB violation records.

This is NOT zero-knowledge proof and NOT full redaction: it pseudonymizes
identifiers with keyed HMAC-SHA256 when a salt is provided and emits a
minimal packet + SHA-256 sidecar. Keep salts secret; do not treat as deletion.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Iterable

from src.cob_ledger import violation_record
from src.cob_reconcile import InvariantViolation


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic_write_bytes(path: str | os.PathLike[str], data: bytes, *, mode: int = 0o600) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix=".tmp_cob_disclosure_")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, str(target))
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def build_disclosure_packet(
    violations: Iterable[InvariantViolation],
    *,
    salt: bytes,
    contract_status: str = "UNVERIFIED_CONTRACT_TERM",
    include_messages: bool = False,
) -> dict[str, Any]:
    if not isinstance(salt, (bytes, bytearray)) or len(salt) < 16:
        raise ValueError("salt must be >=16 bytes")
    records = []
    for v in violations:
        rec = violation_record(v, prev_hash="0" * 64, salt=salt, contract_status=contract_status)
        item = {
            "code": rec["code"],
            "line_id": rec["line_id"],
            "variance_cents": rec["variance_cents"],
            "claim_ref": rec["claim_id"],  # pseudonymized when salt provided
            "contract_status": rec["contract_status"],
            "record_hash": rec["record_hash"],
        }
        if include_messages:
            item["message"] = rec["message"]
        records.append(item)
    payload = {
        "schema": "keystone.cob_disclosure_packet.v1",
        "contract_status": contract_status,
        "pseudonymized": True,
        "id_scheme": "hmac_sha256_trunc16",
        "record_count": len(records),
        "records": records,
    }
    return payload


def write_disclosure_packet(
    violations: Iterable[InvariantViolation],
    out_path: str | os.PathLike[str],
    *,
    salt: bytes,
    contract_status: str = "UNVERIFIED_CONTRACT_TERM",
    include_messages: bool = False,
) -> dict[str, str]:
    packet = build_disclosure_packet(violations, salt=salt, contract_status=contract_status, include_messages=include_messages)
    body = (json.dumps(packet, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _atomic_write_bytes(out_path, body)
    digest = _sha256_bytes(body)
    sidecar = {"sha256": digest, "bytes": len(body), "file": Path(out_path).name, "schema": packet["schema"]}
    sidecar_path = str(out_path) + ".sha256.json"
    sidecar_body = (json.dumps(sidecar, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _atomic_write_bytes(sidecar_path, sidecar_body)
    return {"packet": str(out_path), "sidecar": sidecar_path, "sha256": digest}
