from __future__ import annotations

import hashlib
import hmac
import json
import unittest
from datetime import datetime, timezone

from mini_app.keyring import (
    KeyRing,
    KeyRingError,
    LastSeen,
    SignedBundle,
    canonical_payload_bytes,
    parse_instant,
    verify_signed_bundle,
)

NOW = datetime(2026, 3, 1, tzinfo=timezone.utc)
PUB_A = "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
PUB_B = "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c"


def _keyring(**overrides) -> KeyRing:
    data = {
        "version": 1,
        "epoch": 4,
        "revoked_kids": ["ed25519-2025-q4"],
        "keys": [
            {
                "kid": "ed25519-2026-q1",
                "alg": "Ed25519",
                "public_key_hex": PUB_A,
                "not_before": "2026-01-01T00:00:00Z",
                "not_after": "2026-07-01T00:00:00Z",
                "role": "bundle-signer",
            },
            {
                "kid": "ed25519-2026-q3",
                "alg": "Ed25519",
                "public_key_hex": PUB_B,
                "not_before": "2026-06-15T00:00:00Z",
                "not_after": "2027-01-01T00:00:00Z",
                "role": "bundle-signer",
            },
        ],
    }
    data.update(overrides)
    return KeyRing.from_dict(data)


def _test_verifier(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Deterministic stand-in for Ed25519 in policy tests.

    Real signature checking is Ed25519BundleVerifier (Kotlin), tested against
    RFC 8032 vectors; this fake only proves that the verifier is consulted with
    (key, canonical message, signature) and that its answer is enforced.
    """
    expected = hmac.new(public_key, message, hashlib.sha256).digest()
    return hmac.compare_digest(expected, signature)


def _sign(public_key: bytes, message: bytes) -> bytes:
    return hmac.new(public_key, message, hashlib.sha256).digest()


def _bundle(kid: str = "ed25519-2026-q1", epoch: int = 4, seq: int = 10, payload=None) -> SignedBundle:
    payload = payload if payload is not None else {"claims": 3, "status": "audited"}
    message = canonical_payload_bytes(payload)
    key = bytes.fromhex(PUB_A if kid == "ed25519-2026-q1" else PUB_B)
    return SignedBundle(
        epoch=epoch, seq=seq, kid=kid, payload=payload,
        signature_hex=_sign(key, message).hex(),
    )


class KeyRingSchemaTests(unittest.TestCase):
    def test_valid_keyring_parses(self) -> None:
        ring = _keyring()
        self.assertEqual(ring.epoch, 4)
        self.assertEqual(len(ring.keys), 2)
        self.assertEqual(ring.revoked_kids, frozenset({"ed25519-2025-q4"}))

    def test_rejects_bad_public_key(self) -> None:
        with self.assertRaises(KeyRingError):
            _keyring(keys=[{
                "kid": "bad", "alg": "Ed25519", "public_key_hex": "xyz",
                "not_before": "2026-01-01T00:00:00Z", "not_after": "2026-02-01T00:00:00Z",
                "role": "bundle-signer",
            }])

    def test_rejects_duplicate_kid(self) -> None:
        entry = {
            "kid": "dup", "alg": "Ed25519", "public_key_hex": PUB_A,
            "not_before": "2026-01-01T00:00:00Z", "not_after": "2026-02-01T00:00:00Z",
            "role": "bundle-signer",
        }
        with self.assertRaises(KeyRingError):
            _keyring(keys=[entry, entry])

    def test_rejects_inverted_validity_window(self) -> None:
        with self.assertRaises(KeyRingError):
            _keyring(keys=[{
                "kid": "k", "alg": "Ed25519", "public_key_hex": PUB_A,
                "not_before": "2026-02-01T00:00:00Z", "not_after": "2026-01-01T00:00:00Z",
                "role": "bundle-signer",
            }])

    def test_rejects_naive_timestamp(self) -> None:
        with self.assertRaises(KeyRingError):
            parse_instant("2026-01-01T00:00:00")

    def test_active_keys_respect_window_revocation_and_role(self) -> None:
        ring = _keyring()
        active = ring.active_keys(datetime(2026, 3, 1, tzinfo=timezone.utc))
        self.assertEqual([k.kid for k in active], ["ed25519-2026-q1"])
        # overlap window: both keys valid
        overlap = ring.active_keys(datetime(2026, 6, 20, tzinfo=timezone.utc))
        self.assertEqual([k.kid for k in overlap], ["ed25519-2026-q1", "ed25519-2026-q3"])
        # revoked key never active
        revoked_ring = _keyring(revoked_kids=["ed25519-2026-q1"])
        self.assertEqual(revoked_ring.active_keys(NOW), ())


class SignedBundlePolicyTests(unittest.TestCase):
    def test_canonical_payload_is_order_independent_and_domain_separated(self) -> None:
        a = canonical_payload_bytes({"b": 2, "a": 1})
        b = canonical_payload_bytes({"a": 1, "b": 2})
        self.assertEqual(a, b)
        self.assertTrue(a.startswith(b"keystone-bundle-v1:"))
        self.assertIn(b'{"a":1,"b":2}', a)
        self.assertNotEqual(a, canonical_payload_bytes({"a": 2, "b": 1}))

    def test_valid_bundle_verifies(self) -> None:
        result = verify_signed_bundle(_bundle(), _keyring(), now=NOW, verifier=_test_verifier)
        self.assertTrue(result.ok, result.reason)

    def test_tampered_payload_fails(self) -> None:
        bundle = _bundle()
        tampered = SignedBundle(
            epoch=bundle.epoch, seq=bundle.seq, kid=bundle.kid,
            payload={"claims": 999, "status": "audited"},
            signature_hex=bundle.signature_hex,
        )
        result = verify_signed_bundle(tampered, _keyring(), now=NOW, verifier=_test_verifier)
        self.assertFalse(result.ok)
        self.assertIn("signature", result.reason)

    def test_revoked_key_fails_closed(self) -> None:
        ring = _keyring(revoked_kids=["ed25519-2026-q1"])
        result = verify_signed_bundle(_bundle(), ring, now=NOW, verifier=_test_verifier)
        self.assertFalse(result.ok)
        self.assertIn("revoked", result.reason)

    def test_expired_key_fails_closed(self) -> None:
        later = datetime(2026, 8, 1, tzinfo=timezone.utc)
        result = verify_signed_bundle(
            _bundle(kid="ed25519-2026-q1"), _keyring(), now=later, verifier=_test_verifier
        )
        self.assertFalse(result.ok)
        self.assertIn("not valid", result.reason)

    def test_not_yet_valid_key_fails_closed(self) -> None:
        result = verify_signed_bundle(
            _bundle(kid="ed25519-2026-q3"), _keyring(), now=NOW, verifier=_test_verifier
        )
        self.assertFalse(result.ok)

    def test_overlap_window_accepts_next_key(self) -> None:
        overlap = datetime(2026, 6, 20, tzinfo=timezone.utc)
        result = verify_signed_bundle(
            _bundle(kid="ed25519-2026-q3"), _keyring(), now=overlap, verifier=_test_verifier
        )
        self.assertTrue(result.ok, result.reason)

    def test_unknown_kid_fails(self) -> None:
        bundle = _bundle()
        unknown = SignedBundle(bundle.epoch, bundle.seq, "ed25519-unknown", bundle.payload, bundle.signature_hex)
        result = verify_signed_bundle(unknown, _keyring(), now=NOW, verifier=_test_verifier)
        self.assertFalse(result.ok)
        self.assertIn("unknown", result.reason)

    def test_epoch_regression_fails(self) -> None:
        result = verify_signed_bundle(
            _bundle(epoch=3, seq=99), _keyring(), now=NOW, verifier=_test_verifier,
            last_seen=LastSeen(epoch=4, seq=10),
        )
        self.assertFalse(result.ok)
        self.assertIn("epoch regressed", result.reason)

    def test_replayed_seq_fails(self) -> None:
        result = verify_signed_bundle(
            _bundle(epoch=4, seq=10), _keyring(), now=NOW, verifier=_test_verifier,
            last_seen=LastSeen(epoch=4, seq=10),
        )
        self.assertFalse(result.ok)
        self.assertIn("replay", result.reason)

    def test_newer_seq_with_same_epoch_passes(self) -> None:
        result = verify_signed_bundle(
            _bundle(epoch=4, seq=11), _keyring(), now=NOW, verifier=_test_verifier,
            last_seen=LastSeen(epoch=4, seq=10),
        )
        self.assertTrue(result.ok, result.reason)

    def test_malformed_bundle_signature_length_rejected(self) -> None:
        with self.assertRaises(KeyRingError):
            SignedBundle.from_dict({"epoch": 1, "seq": 1, "kid": "k", "payload": {}, "signature_hex": "abcd"})


if __name__ == "__main__":
    unittest.main()
