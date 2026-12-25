#!/usr/bin/env python3
"""Zero-dependency Python stdlib Ed25519 bundle verifier.

Validates a signed bundle JSON against a key-ring JSON with:
- RFC 8785-style canonical JSON serialization (sorted keys, compact separators)
- Optional domain-separation prefix
- Key-ring lookup by kid, algorithm check, validity window (ISO-8601 UTC),
  and revoked_kids / per-key revocation enforcement
- Monotonic epoch & optional bundle sequence (seq) checks persisted via
  atomic state updates (tempfile.mkstemp + fsync + os.replace)
- Pure-stdlib RFC 8032 Ed25519 signature verification (no third-party deps)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Curve25519 / Ed25519 field prime p = 2^255 - 19
P = (1 << 255) - 19
# Group order L
L = (1 << 252) + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, P - 2, P)) % P
I = pow(2, (P - 1) // 4, P)


def _modp_inv(x: int) -> int:
    return pow(x, P - 2, P)


def _recover_x(y: int, sign: int) -> int | None:
    if y >= P:
        return None
    y2 = (y * y) % P
    u = (y2 - 1) % P
    v = (D * y2 + 1) % P
    v_inv = _modp_inv(v)
    x2 = (u * v_inv) % P
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P != 0:
        x = (x * I) % P
        if (x * x - x2) % P != 0:
            return None
    if (x & 1) != sign:
        x = (-x) % P
    if x == 0 and sign != 0:
        return None
    return x


@dataclass(frozen=True)
class _Point:
    x: int
    y: int
    z: int
    t: int


_IDENTITY = _Point(0, 1, 1, 0)
_B_Y = (4 * _modp_inv(5)) % P
_B_X = _recover_x(_B_Y, 0)
assert _B_X is not None
_BASEPOINT = _Point(_B_X, _B_Y, 1, (_B_X * _B_Y) % P)


def _point_add(p: _Point, q: _Point) -> _Point:
    a = ((p.y - p.x) * (q.y - q.x)) % P
    b = ((p.y + p.x) * (q.y + q.x)) % P
    c = (p.t * 2 * D * q.t) % P
    d = (p.z * 2 * q.z) % P
    e = (b - a) % P
    f = (d - c) % P
    g = (d + c) % P
    h = (b + a) % P
    return _Point(
        x=(e * f) % P,
        y=(g * h) % P,
        z=(f * g) % P,
        t=(e * h) % P,
    )


def _point_mul(p: _Point, scalar: int) -> _Point:
    result = _IDENTITY
    addend = p
    while scalar > 0:
        if scalar & 1:
            result = _point_add(result, addend)
        addend = _point_add(addend, addend)
        scalar >>= 1
    return result


def _point_encode(p: _Point) -> bytes:
    z_inv = _modp_inv(p.z)
    x = (p.x * z_inv) % P
    y = (p.y * z_inv) % P
    val = y | ((x & 1) << 255)
    return val.to_bytes(32, "little")


def _point_decode(s: bytes) -> _Point | None:
    if len(s) != 32:
        return None
    y_int = int.from_bytes(s, "little")
    sign = (y_int >> 255) & 1
    y = y_int & ((1 << 255) - 1)
    x = _recover_x(y, sign)
    if x is None:
        return None
    return _Point(x=x, y=y, z=1, t=(x * y) % P)


def _points_equal(p: _Point, q: _Point) -> bool:
    return ((p.x * q.z - q.x * p.z) % P == 0) and (
        (p.y * q.z - q.y * p.z) % P == 0
    )


def ed25519_verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    if len(public_key) != 32 or len(signature) != 64:
        return False
    a_point = _point_decode(public_key)
    if a_point is None:
        return False

    r_bytes = signature[:32]
    s = int.from_bytes(signature[32:], "little")
    if s >= L:
        return False

    r_point = _point_decode(r_bytes)
    if r_point is None:
        return False

    h = int.from_bytes(
        hashlib.sha512(r_bytes + public_key + message).digest(),
        "little",
    ) % L

    lhs = _point_mul(_BASEPOINT, s)
    rhs = _point_add(r_point, _point_mul(a_point, h))

    # Reject small-order / torsion-contaminated points via cofactor check
    lhs_8 = _point_mul(lhs, 8)
    rhs_8 = _point_mul(rhs, 8)
    return _points_equal(lhs_8, rhs_8)


def canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def parse_iso8601_utc(value: str) -> datetime:
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def decode_hex_bytes(value: str, expected_len: int, label: str) -> bytes:
    cleaned = value.strip()
    if len(cleaned) != expected_len * 2:
        raise ValueError(f"{label} must be {expected_len * 2} hex chars")
    raw = bytes.fromhex(cleaned)
    if len(raw) != expected_len:
        raise ValueError(f"{label} invalid byte length")
    return raw


def load_state(state_path: Path) -> dict[str, int]:
    if not state_path.exists():
        return {"epoch": 0, "seq": 0}
    data = json.loads(state_path.read_text(encoding="utf-8"))
    epoch = int(data.get("epoch", 0))
    seq = int(data.get("seq", 0))
    if epoch < 0 or seq < 0:
        raise ValueError("persisted state counters must be non-negative")
    return {"epoch": epoch, "seq": seq}


def save_state_atomic(state_path: Path, state: dict[str, int]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = (
        json.dumps(state, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(
        prefix=".verifier_state_",
        suffix=".tmp",
        dir=str(state_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, 0o600)
        view = memoryview(payload)
        written = 0
        while written < len(payload):
            n = os.write(fd, view[written:])
            written += n
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(tmp_path, state_path)
    finally:
        if fd >= 0:
            os.close(fd)
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def verify_bundle(
    keyring: dict[str, Any],
    bundle: dict[str, Any],
    state: dict[str, int],
    *,
    now: datetime,
    domain_prefix: str = "keystone-bundle-v1:",
) -> dict[str, Any]:
    kid = str(bundle.get("kid", "")).strip()
    if not kid:
        raise ValueError("bundle missing kid")

    sig_hex = str(bundle.get("signature_hex", "")).strip()
    signature = decode_hex_bytes(sig_hex, 64, "signature_hex")

    if "payload" not in bundle:
        raise ValueError("bundle missing payload")
    payload = bundle["payload"]

    epoch = bundle.get("epoch")
    if not isinstance(epoch, int) or isinstance(epoch, bool) or epoch < 1:
        raise ValueError("bundle epoch must be a positive integer")

    seq = bundle.get("seq", 0)
    if not isinstance(seq, int) or isinstance(seq, bool) or seq < 0:
        raise ValueError("bundle seq must be a non-negative integer")

    # Monotonic epoch & sequence checks
    prev_epoch = state["epoch"]
    prev_seq = state["seq"]
    if epoch < prev_epoch:
        raise ValueError(
            f"epoch regression rejected: bundle epoch {epoch} < last {prev_epoch}"
        )
    if epoch == prev_epoch and seq <= prev_seq:
        raise ValueError(
            f"seq regression/replay rejected at epoch {epoch}: seq {seq} <= last {prev_seq}"
        )

    # Revocation check against top-level keyring
    revoked_kids = {str(x) for x in keyring.get("revoked_kids", [])}
    if kid in revoked_kids:
        raise ValueError(f"key id revoked in keyring: {kid}")

    # Key lookup
    keys = keyring.get("keys", [])
    matched_key = None
    for entry in keys:
        if str(entry.get("kid", "")) == kid:
            matched_key = entry
            break
    if matched_key is None:
        raise ValueError(f"unknown kid in keyring: {kid}")

    if matched_key.get("revoked") is True:
        raise ValueError(f"key marked revoked: {kid}")

    alg = str(matched_key.get("alg", ""))
    if alg != "Ed25519":
        raise ValueError(f"unsupported algorithm for {kid}: {alg}")

    not_before = parse_iso8601_utc(str(matched_key["not_before"]))
    not_after = parse_iso8601_utc(str(matched_key["not_after"]))
    if now < not_before:
        raise ValueError(f"key {kid} not yet valid (not_before={not_before.isoformat()})")
    if now >= not_after:
        raise ValueError(f"key {kid} expired (not_after={not_after.isoformat()})")

    pub_bytes = decode_hex_bytes(
        str(matched_key.get("public_key_hex", "")),
        32,
        "public_key_hex",
    )

    signing_input = (
        domain_prefix.encode("utf-8")
        + f"{epoch}:{seq}:{kid}:".encode("utf-8")
        + canonical_json_bytes(payload)
    )

    if not ed25519_verify(pub_bytes, signing_input, signature):
        raise ValueError(f"Ed25519 signature verification failed for kid {kid}")

    return {
        "valid": True,
        "kid": kid,
        "epoch": epoch,
        "seq": seq,
        "verified_at": now.isoformat(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify an Ed25519 bundle with key-ring revocation and monotonic epoch checks."
    )
    parser.add_argument("keyring", type=Path, help="Path to key-ring JSON")
    parser.add_argument("bundle", type=Path, help="Path to signed bundle JSON")
    parser.add_argument(
        "--state",
        type=Path,
        required=True,
        help="Path to persisted monotonic counter state JSON",
    )
    parser.add_argument(
        "--domain-prefix",
        default="keystone-bundle-v1:",
        help="Domain separation prefix prepended before signing",
    )
    parser.add_argument(
        "--now",
        default=None,
        help="Optional ISO-8601 UTC timestamp override for offline verification tests",
    )
    parser.add_argument(
        "--no-persist",
        action="store_true",
        help="Verify without updating --state on success",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit JSON result",
    )
    args = parser.parse_args(argv)

    try:
        keyring = json.loads(args.keyring.read_text(encoding="utf-8"))
        bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
        now = (
            parse_iso8601_utc(args.now)
            if args.now
            else datetime.now(timezone.utc)
        )
        state = load_state(args.state)
        result = verify_bundle(
            keyring,
            bundle,
            state,
            now=now,
            domain_prefix=args.domain_prefix,
        )
        if not args.no_persist:
            next_state = {
                "epoch": int(result["epoch"]),
                "seq": int(result["seq"]),
            }
            save_state_atomic(args.state, next_state)
            result["state_persisted"] = True
        else:
            result["state_persisted"] = False
    except Exception as exc:
        err = {"valid": False, "error": str(exc)}
        if args.json:
            print(json.dumps(err, sort_keys=True))
        else:
            print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        print(
            f"VALID: kid={result['kid']} epoch={result['epoch']} seq={result['seq']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
