"""Offline key-ring and signed-bundle verification policy (stdlib only).

This module owns the *policy* layer of key rotation: strict key-ring schema
validation, validity windows, revocation, monotonic epoch/sequence checks and
canonical signed payloads. Actual Ed25519 signature checking is injected as a
callable so the Python runtime stays free of cryptographic dependencies (the
Kotlin Ed25519BundleVerifier owns that, verified against RFC 8032 vectors).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Mapping

DOMAIN_PREFIX = b"keystone-bundle-v1:"
SIGNER_ROLE = "bundle-signer"


class KeyRingError(ValueError):
    """The key ring or bundle is structurally invalid."""


def parse_instant(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise KeyRingError("timestamp must be a non-empty ISO-8601 string")
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise KeyRingError(f"invalid timestamp: {value!r}") from exc
    if parsed.tzinfo is None:
        raise KeyRingError(f"timestamp must carry a timezone: {value!r}")
    return parsed.astimezone(timezone.utc)


def _require(mapping: Mapping, key: str, kind: type, where: str):
    if key not in mapping:
        raise KeyRingError(f"{where}: missing required field {key!r}")
    value = mapping[key]
    if not isinstance(value, kind):
        raise KeyRingError(f"{where}: field {key!r} must be {kind.__name__}")
    return value


@dataclass(frozen=True)
class KeyEntry:
    kid: str
    alg: str
    public_key_hex: str
    not_before: datetime
    not_after: datetime
    role: str

    @classmethod
    def from_dict(cls, data: Mapping) -> "KeyEntry":
        if not isinstance(data, Mapping):
            raise KeyRingError("keys[] entries must be objects")
        kid = _require(data, "kid", str, "key")
        alg = _require(data, "alg", str, "key")
        pub = _require(data, "public_key_hex", str, "key")
        role = _require(data, "role", str, "key")
        not_before = parse_instant(_require(data, "not_before", str, "key"))
        not_after = parse_instant(_require(data, "not_after", str, "key"))
        if not kid.strip():
            raise KeyRingError("key: kid must not be blank")
        if alg != "Ed25519":
            raise KeyRingError(f"key {kid}: unsupported alg {alg!r}")
        if len(pub) != 64 or any(c not in "0123456789abcdef" for c in pub.lower()):
            raise KeyRingError(f"key {kid}: public_key_hex must be 64 hex characters")
        if not not_before < not_after:
            raise KeyRingError(f"key {kid}: not_before must be before not_after")
        return cls(kid=kid, alg=alg, public_key_hex=pub.lower(),
                   not_before=not_before, not_after=not_after, role=role)

    def valid_at(self, at: datetime) -> bool:
        return self.not_before <= at < self.not_after

    def public_key_bytes(self) -> bytes:
        return bytes.fromhex(self.public_key_hex)


@dataclass(frozen=True)
class KeyRing:
    version: int
    epoch: int
    revoked_kids: frozenset[str]
    keys: tuple[KeyEntry, ...]

    @classmethod
    def from_dict(cls, data: Mapping) -> "KeyRing":
        if not isinstance(data, Mapping):
            raise KeyRingError("key ring must be a JSON object")
        version = _require(data, "version", int, "keyring")
        epoch = _require(data, "epoch", int, "keyring")
        if version != 1:
            raise KeyRingError(f"unsupported key ring version: {version}")
        if epoch < 0:
            raise KeyRingError("epoch must be non-negative")
        revoked_raw = data.get("revoked_kids", [])
        if not isinstance(revoked_raw, list) or not all(isinstance(x, str) for x in revoked_raw):
            raise KeyRingError("revoked_kids must be a list of strings")
        keys_raw = _require(data, "keys", list, "keyring")
        if not keys_raw:
            raise KeyRingError("key ring must contain at least one key")
        keys = tuple(KeyEntry.from_dict(item) for item in keys_raw)
        kids = [k.kid for k in keys]
        if len(set(kids)) != len(kids):
            raise KeyRingError("duplicate kid in key ring")
        return cls(version=version, epoch=epoch,
                   revoked_kids=frozenset(revoked_raw), keys=keys)

    def find(self, kid: str) -> KeyEntry | None:
        return next((k for k in self.keys if k.kid == kid), None)

    def active_keys(self, at: datetime, role: str = SIGNER_ROLE) -> tuple[KeyEntry, ...]:
        return tuple(
            k for k in self.keys
            if k.role == role and k.kid not in self.revoked_kids and k.valid_at(at)
        )

    def is_revoked(self, kid: str) -> bool:
        return kid in self.revoked_kids


@dataclass(frozen=True)
class SignedBundle:
    epoch: int
    seq: int
    kid: str
    payload: Mapping
    signature_hex: str

    @classmethod
    def from_dict(cls, data: Mapping) -> "SignedBundle":
        if not isinstance(data, Mapping):
            raise KeyRingError("bundle must be a JSON object")
        epoch = _require(data, "epoch", int, "bundle")
        seq = _require(data, "seq", int, "bundle")
        kid = _require(data, "kid", str, "bundle")
        payload = _require(data, "payload", dict, "bundle")
        sig = _require(data, "signature_hex", str, "bundle")
        if epoch < 0 or seq < 0:
            raise KeyRingError("bundle epoch/seq must be non-negative")
        if len(sig) != 128:
            raise KeyRingError("bundle signature_hex must be 128 hex characters")
        try:
            bytes.fromhex(sig)
        except ValueError as exc:
            raise KeyRingError("bundle signature_hex is not valid hex") from exc
        return cls(epoch=epoch, seq=seq, kid=kid, payload=payload, signature_hex=sig.lower())

    def signature_bytes(self) -> bytes:
        return bytes.fromhex(self.signature_hex)


def canonical_payload_bytes(payload: Mapping) -> bytes:
    """Domain-separated, sorted-key JSON: byte-identical for equal payloads."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return DOMAIN_PREFIX + encoded.encode("utf-8")


@dataclass(frozen=True)
class VerificationResult:
    ok: bool
    reason: str


SignatureVerifier = Callable[[bytes, bytes, bytes], bool]


@dataclass(frozen=True)
class LastSeen:
    epoch: int
    seq: int


def verify_signed_bundle(
    bundle: SignedBundle,
    keyring: KeyRing,
    *,
    now: datetime,
    verifier: SignatureVerifier,
    last_seen: LastSeen | None = None,
) -> VerificationResult:
    """Fail-closed verification of a signed bundle against the key ring."""
    now = now.astimezone(timezone.utc)

    if last_seen is not None:
        if bundle.epoch < last_seen.epoch:
            return VerificationResult(False, f"epoch regressed: {bundle.epoch} < {last_seen.epoch}")
        if bundle.epoch == last_seen.epoch and bundle.seq <= last_seen.seq:
            return VerificationResult(False, f"replay: seq {bundle.seq} <= {last_seen.seq}")

    key = keyring.find(bundle.kid)
    if key is None:
        return VerificationResult(False, f"unknown kid: {bundle.kid}")
    if keyring.is_revoked(key.kid):
        return VerificationResult(False, f"revoked kid: {key.kid}")
    if not key.valid_at(now):
        return VerificationResult(
            False,
            f"key {key.kid} not valid at {now.isoformat()} "
            f"(window {key.not_before.isoformat()}..{key.not_after.isoformat()})",
        )

    message = canonical_payload_bytes(bundle.payload)
    if not verifier(key.public_key_bytes(), message, bundle.signature_bytes()):
        return VerificationResult(False, "signature verification failed")
    return VerificationResult(True, "verified")
