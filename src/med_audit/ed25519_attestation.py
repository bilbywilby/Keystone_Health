"""Offline Ed25519 packet/bundle attestation using RFC 8032 pure-Python fallback.

Uses Python stdlib hashlib (SHA-512) and integer modular arithmetic so Termux builds
without external native crypto wheels can verify manifests deterministically.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, P - 2, P)) % P


def _inv(x: int) -> int:
    return pow(x, P - 2, P)


def _edwards_add(p1: tuple[int, int], p2: tuple[int, int]) -> tuple[int, int]:
    x1, y1 = p1
    x2, y2 = p2
    x1y2 = (x1 * y2) % P
    y1x2 = (y1 * x2) % P
    y1y2 = (y1 * y2) % P
    x1x2 = (x1 * x2) % P
    dxy = (D * x1x2 % P * y1y2) % P
    x3 = ((x1y2 + y1x2) * _inv((1 + dxy) % P)) % P
    y3 = ((y1y2 + x1x2) * _inv((1 - dxy) % P)) % P
    return (x3, y3)


def _scalar_mult(pt: tuple[int, int], s: int) -> tuple[int, int]:
    res = (0, 1)
    cur = pt
    while s > 0:
        if s & 1:
            res = _edwards_add(res, cur)
        cur = _edwards_add(cur, cur)
        s >>= 1
    return res


def _recover_x(y: int, sign: int) -> int | None:
    if y >= P:
        return None
    y2 = (y * y) % P
    u = (y2 - 1) % P
    v = (D * y2 + 1) % P
    x2 = (u * _inv(v)) % P
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P != 0:
        i = pow(2, (P - 1) // 4, P)
        x = (x * i) % P
        if (x * x - x2) % P != 0:
            return None
    if (x & 1) != sign:
        x = (-x) % P
    return x


def _base_point() -> tuple[int, int]:
    by = (4 * _inv(5)) % P
    bx = _recover_x(by, 0)
    assert bx is not None
    return (bx, by)


BASE_POINT = _base_point()


def _h(data: bytes) -> bytes:
    return hashlib.sha512(data).digest()


def _pt_encode(pt: tuple[int, int]) -> bytes:
    x, y = pt
    out = bytearray(y.to_bytes(32, "little"))
    out[31] |= (x & 1) << 7
    return bytes(out)


def _pt_decode(enc: bytes) -> tuple[int, int] | None:
    if len(enc) != 32:
        return None
    sign = (enc[31] >> 7) & 1
    arr = bytearray(enc)
    arr[31] &= 0x7F
    y = int.from_bytes(arr, "little")
    x = _recover_x(y, sign)
    if x is None:
        return None
    return (x, y)


def ed25519_public_from_seed(seed_32: bytes) -> bytes:
    if len(seed_32) != 32:
        raise ValueError("Ed25519 seed must be 32 bytes")
    h = bytearray(_h(seed_32)[:32])
    h[0] &= 248
    h[31] &= 127
    h[31] |= 64
    s = int.from_bytes(h, "little")
    return _pt_encode(_scalar_mult(BASE_POINT, s))


def ed25519_sign(seed_32: bytes, msg: bytes) -> bytes:
    if len(seed_32) != 32:
        raise ValueError("Ed25519 seed must be 32 bytes")
    digest = _h(seed_32)
    h = bytearray(digest[:32])
    h[0] &= 248
    h[31] &= 127
    h[31] |= 64
    s = int.from_bytes(h, "little")
    prefix = digest[32:]
    pub = _pt_encode(_scalar_mult(BASE_POINT, s))
    r = int.from_bytes(_h(prefix + msg), "little") % L
    R = _scalar_mult(BASE_POINT, r)
    R_enc = _pt_encode(R)
    k = int.from_bytes(_h(R_enc + pub + msg), "little") % L
    S = (r + k * s) % L
    return R_enc + S.to_bytes(32, "little")


def ed25519_verify(pub_32: bytes, msg: bytes, sig_64: bytes) -> bool:
    if len(pub_32) != 32 or len(sig_64) != 64:
        return False
    A = _pt_decode(pub_32)
    R = _pt_decode(sig_64[:32])
    if A is None or R is None:
        return False
    S = int.from_bytes(sig_64[32:], "little")
    if S >= L:
        return False
    k = int.from_bytes(_h(sig_64[:32] + pub_32 + msg), "little") % L
    lhs = _scalar_mult(BASE_POINT, S)
    rhs = _edwards_add(R, _scalar_mult(A, k))
    return lhs == rhs


def sign_manifest(manifest_path: Path, seed_32: bytes, out_sig_path: Path, *, key_id: str | None = None) -> dict[str, str]:
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    pub = ed25519_public_from_seed(seed_32)
    sig = ed25519_sign(seed_32, manifest_bytes)
    payload = {
        "algorithm": "Ed25519-RFC8032",
        "manifest_sha256": manifest_sha,
        "public_key_hex": pub.hex(),
        "signature_hex": sig.hex(),
    }
    if key_id:
        payload["key_id"] = str(key_id)
    out_sig_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def verify_manifest_signature(
    manifest_path: Path,
    sig_path: Path,
    *,
    expected_public_key_hex: str | None = None,
    expected_key_id: str | None = None,
) -> bool:
    payload = json.loads(sig_path.read_text(encoding="utf-8"))
    manifest_bytes = manifest_path.read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != payload.get("manifest_sha256"):
        return False
    pub_hex = str(payload.get("public_key_hex", ""))
    if expected_public_key_hex and pub_hex.lower() != expected_public_key_hex.strip().lower():
        return False
    if expected_key_id and str(payload.get("key_id", "")) != expected_key_id:
        return False
    pub = bytes.fromhex(pub_hex)
    sig = bytes.fromhex(str(payload.get("signature_hex", "")))
    return ed25519_verify(pub, manifest_bytes, sig)
