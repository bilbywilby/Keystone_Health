#!/usr/bin/env python3
"""Zero-dependency Python stdlib offline Ed25519 bundle signer.

Produces signed bundle JSON matching the verifier's signing contract:
- Domain-separated canonical JSON payload:
    domain_prefix.encode("utf-8")
    + f"{epoch}:{seq}:{kid}:".encode("utf-8")
    + canonical_json_bytes(payload)
- Pure-stdlib RFC 8032 Ed25519 signing (no third-party dependencies)
- Optional key-ring validation (checks kid exists, isn't revoked, matches
  derived public key, and satisfies validity window if --now is supplied)
- Atomic output write (tempfile.mkstemp + 0600 chmod + fsync + os.replace)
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

# Curve25519 / Ed25519 constants (RFC 8032)
P = (1 << 255) - 19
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
    x2 = (u * _modp_inv(v)) % P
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


def _expand_seed(seed: bytes) -> tuple[int, bytes, bytes]:
    if len(seed) != 32:
        raise ValueError("Ed25519 seed must be 32 bytes")
    h = hashlib.sha512(seed).digest()
    a_bytes = bytearray(h[:32])
    a_bytes[0] &= 248
    a_bytes[31] &= 127
    a_bytes[31] |= 64
    scalar = int.from_bytes(bytes(a_bytes), "little")
    prefix = h[32:]
    pub_bytes = _point_encode(_point_mul(_BASEPOINT, scalar))
    return scalar, prefix, pub_bytes


def ed25519_sign(seed: bytes, message: bytes) -> tuple[bytes, bytes]:
    scalar, prefix, pub_bytes = _expand_seed(seed)
    r = int.from_bytes(hashlib.sha512(prefix + message).digest(), "little") % L
    r_point = _point_mul(_BASEPOINT, r)
    r_bytes = _point_encode(r_point)
    k = int.from_bytes(
        hashlib.sha512(r_bytes + pub_bytes + message).digest(),
        "little",
    ) % L
    s = (r + k * scalar) % L
    return r_bytes + s.to_bytes(32, "little"), pub_bytes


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


def decode_seed_hex(raw_text: str) -> bytes:
    cleaned = raw_text.strip()
    if len(cleaned) != 64:
        raise ValueError("seed hex must be 64 characters (32 bytes)")
    seed = bytes.fromhex(cleaned)
    if len(seed) != 32:
        raise ValueError("seed invalid byte length")
    return seed


def write_json_atomic(out_path: Path, data: dict[str, Any]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(data, sort_keys=True, indent=2) + "\n").encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(
        prefix=".bundle_",
        suffix=".tmp",
        dir=str(out_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, 0o600)
        view = memoryview(encoded)
        written = 0
        while written < len(encoded):
            written += os.write(fd, view[written:])
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(tmp_path, out_path)
    finally:
        if fd >= 0:
            os.close(fd)
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def validate_against_keyring(
    keyring: dict[str, Any],
    kid: str,
    derived_pub_hex: str,
    now: datetime | None,
) -> None:
    revoked_kids = {str(x) for x in keyring.get("revoked_kids", [])}
    if kid in revoked_kids:
        raise ValueError(f"cannot sign with revoked kid: {kid}")

    entry = None
    for item in keyring.get("keys", []):
        if str(item.get("kid", "")) == kid:
            entry = item
            break
    if entry is None:
        raise ValueError(f"kid not found in keyring: {kid}")
    if entry.get("revoked") is True:
        raise ValueError(f"key marked revoked in keyring: {kid}")
    if str(entry.get("alg", "")) != "Ed25519":
        raise ValueError(f"unsupported keyring algorithm for {kid}")

    expected_pub = str(entry.get("public_key_hex", "")).strip().lower()
    if expected_pub != derived_pub_hex.lower():
        raise ValueError(f"seed public key does not match keyring entry for {kid}")

    if now is not None:
        not_before = parse_iso8601_utc(str(entry["not_before"]))
        not_after = parse_iso8601_utc(str(entry["not_after"]))
        if now < not_before:
            raise ValueError(f"key {kid} not yet valid at {now.isoformat()}")
        if now >= not_after:
            raise ValueError(f"key {kid} expired at {now.isoformat()}")


def build_signed_bundle(
    *,
    kid: str,
    epoch: int,
    seq: int,
    payload: Any,
    seed: bytes,
    domain_prefix: str = "keystone-bundle-v1:",
    keyring: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 1:
        raise ValueError("epoch must be a positive integer")
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
        raise ValueError("seq must be a non-negative integer")
    kid = kid.strip()
    if not kid:
        raise ValueError("kid must be non-empty")

    signing_input = (
        domain_prefix.encode("utf-8")
        + f"{epoch}:{seq}:{kid}:".encode("utf-8")
        + canonical_json_bytes(payload)
    )
    signature, derived_pub = ed25519_sign(seed, signing_input)

    if keyring is not None:
        validate_against_keyring(keyring, kid, derived_pub.hex(), now)

    return {
        "kid": kid,
        "epoch": epoch,
        "seq": seq,
        "payload": payload,
        "signature_hex": signature.hex(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sign a bundle JSON offline using RFC 8032 Ed25519."
    )
    parser.add_argument("--kid", required=True, help="Key ID in the key-ring")
    parser.add_argument("--epoch", type=int, required=True, help="Monotonic epoch (>= 1)")
    parser.add_argument("--seq", type=int, default=0, help="Bundle sequence (>= 0)")
    parser.add_argument(
        "--payload",
        type=Path,
        required=True,
        help="Path to JSON payload file to sign",
    )
    parser.add_argument(
        "--seed-file",
        type=Path,
        required=True,
        help="Path to file containing 64-char hex Ed25519 seed",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output path for signed bundle JSON",
    )
    parser.add_argument(
        "--keyring",
        type=Path,
        default=None,
        help="Optional key-ring JSON to pre-check kid, revocation, and pubkey match",
    )
    parser.add_argument(
        "--now",
        default=None,
        help="Optional ISO-8601 UTC timestamp for validity-window check with --keyring",
    )
    parser.add_argument(
        "--domain-prefix",
        default="keystone-bundle-v1:",
        help="Domain separation prefix matching the verifier",
    )
    args = parser.parse_args(argv)

    try:
        payload = json.loads(args.payload.read_text(encoding="utf-8"))
        seed = decode_seed_hex(args.seed_file.read_text(encoding="utf-8"))
        keyring = (
            json.loads(args.keyring.read_text(encoding="utf-8"))
            if args.keyring
            else None
        )
        now = parse_iso8601_utc(args.now) if args.now else None
        bundle = build_signed_bundle(
            kid=args.kid,
            epoch=args.epoch,
            seq=args.seq,
            payload=payload,
            seed=seed,
            domain_prefix=args.domain_prefix,
            keyring=keyring,
            now=now,
        )
        write_json_atomic(args.out, bundle)
    except Exception as exc:
        print(f"SIGN_ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"SIGNED: out={args.out} kid={bundle['kid']} epoch={bundle['epoch']} seq={bundle['seq']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
