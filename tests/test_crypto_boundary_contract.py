"""Contract tests for src/crypto_boundary.py.

Covers the RFC 8032 section 7.1 Test 1 vector through the fallback seam, the
"a Kotlin False is never overridden" rule, SHA-256 hex verification, and the
stdlib-purity AST gate.
"""

import hashlib
import unittest

from src.crypto_boundary import (
    audit_python_stdlib_imports,
    sha256_hex,
    verify_ed25519_spki,
    verify_sha256_hex,
)

# RFC 8032 section 7.1, TEST 1 (empty message).
RFC8032_TEST1_PUBLIC_KEY = bytes.fromhex(
    "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
)
RFC8032_TEST1_MESSAGE = b""
RFC8032_TEST1_SIGNATURE = bytes.fromhex(
    "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
    "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
)

# X.509 SubjectPublicKeyInfo wrapper for a raw Ed25519 key.
SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")


def _spki(raw_public_key: bytes) -> bytes:
    return SPKI_PREFIX + raw_public_key


def _ed25519_verify_reference(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Minimal RFC 8032 verifier used only as the injected fallback in tests."""
    q = 2**255 - 19
    order = 2**252 + 27742317777372353535851937790883648493
    d = -121665 * pow(121666, q - 2, q) % q
    base = (
        15112221349535400772501151409588531511454012693041857206046113283949847762202,
        46316835694926478169428394003475163141307993866256225615783033603165251855960,
    )

    def decode_point(encoded: bytes):
        y = int.from_bytes(encoded, "little") & ((1 << 255) - 1)
        sign = encoded[31] >> 7
        x2 = (y * y - 1) * pow(d * y * y + 1, q - 2, q) % q
        x = pow(x2, (q + 3) // 8, q)
        if (x * x - x2) % q != 0:
            x = x * pow(2, (q - 1) // 4, q) % q
        if (x * x - x2) % q != 0:
            return None
        if x & 1 != sign:
            x = q - x
        return (x, y)

    def add(p, r):
        x1, y1 = p
        x2, y2 = r
        t = d * x1 * x2 * y1 * y2 % q
        den_x = (1 + t) % q
        den_y = (1 - t) % q
        x3 = (x1 * y2 + x2 * y1) * pow(den_x, q - 2, q) % q
        y3 = (y1 * y2 + x1 * x2) * pow(den_y, q - 2, q) % q
        return (x3, y3)

    def mul(point, scalar):
        result = (0, 1)
        while scalar:
            if scalar & 1:
                result = add(result, point)
            point = add(point, point)
            scalar >>= 1
        return result

    key_point = decode_point(public_key)
    r_point = decode_point(signature[:32])
    s = int.from_bytes(signature[32:], "little")
    if key_point is None or r_point is None or s >= order:
        return False
    challenge = int.from_bytes(
        hashlib.sha512(signature[:32] + public_key + message).digest(), "little"
    ) % order
    return mul(base, s) == add(r_point, mul(key_point, challenge))


class Ed25519BoundaryTests(unittest.TestCase):
    def test_rfc8032_test1_vector_through_fallback(self):
        self.assertTrue(
            _ed25519_verify_reference(
                RFC8032_TEST1_PUBLIC_KEY,
                RFC8032_TEST1_MESSAGE,
                RFC8032_TEST1_SIGNATURE,
            ),
            "the reference verifier must accept the RFC 8032 test vector",
        )
        calls = []

        def bridge(spki, payload, signature, sdk_int):
            raise RuntimeError("bridge unavailable")

        def fallback(spki, payload, signature):
            calls.append(signature)
            return _ed25519_verify_reference(
                spki[len(SPKI_PREFIX):], payload, signature
            )

        self.assertTrue(
            verify_ed25519_spki(
                _spki(RFC8032_TEST1_PUBLIC_KEY),
                RFC8032_TEST1_MESSAGE,
                RFC8032_TEST1_SIGNATURE,
                kotlin_verifier=bridge,
                rfc8032_fallback=fallback,
            )
        )
        self.assertEqual([RFC8032_TEST1_SIGNATURE], calls)

    def test_kotlin_false_is_never_overridden_by_fallback(self):
        fallback_calls = []

        def fallback(spki, payload, signature):
            fallback_calls.append(signature)
            return True

        result = verify_ed25519_spki(
            _spki(RFC8032_TEST1_PUBLIC_KEY),
            RFC8032_TEST1_MESSAGE,
            RFC8032_TEST1_SIGNATURE,
            kotlin_verifier=lambda spki, payload, signature, sdk_int: False,
            rfc8032_fallback=fallback,
        )
        self.assertFalse(result)
        self.assertEqual([], fallback_calls, "fallback must not run after a Kotlin False")

    def test_bridge_error_without_fallback_is_false(self):
        def bridge(spki, payload, signature, sdk_int):
            raise ValueError("boom")

        self.assertFalse(
            verify_ed25519_spki(
                _spki(RFC8032_TEST1_PUBLIC_KEY),
                RFC8032_TEST1_MESSAGE,
                RFC8032_TEST1_SIGNATURE,
                kotlin_verifier=bridge,
            )
        )

    def test_empty_material_short_circuits_without_calling_bridge(self):
        calls = []

        def bridge(spki, payload, signature, sdk_int):
            calls.append(spki)
            return True

        self.assertFalse(
            verify_ed25519_spki(b"", b"payload", b"sig", kotlin_verifier=bridge)
        )
        self.assertFalse(
            verify_ed25519_spki(b"spki", b"payload", b"", kotlin_verifier=bridge)
        )
        self.assertEqual([], calls)


class Sha256BoundaryTests(unittest.TestCase):
    def test_sha256_hex_roundtrip_and_normalization(self):
        payload = b"keystone"
        digest = sha256_hex(payload)
        self.assertEqual(64, len(digest))
        self.assertTrue(verify_sha256_hex(payload, digest))
        self.assertTrue(verify_sha256_hex(payload, digest.upper()))
        self.assertTrue(verify_sha256_hex(payload, f"  {digest}\n"))
        self.assertFalse(verify_sha256_hex(payload, "0" * 64))
        self.assertFalse(verify_sha256_hex(payload, "zz" * 32))
        self.assertFalse(verify_sha256_hex(payload, digest[:-1]))


class StdlibPurityGateTests(unittest.TestCase):
    def test_stdlib_and_platform_modules_pass(self):
        source = "import json\nimport java\nfrom pathlib import Path\n"
        self.assertEqual([], audit_python_stdlib_imports(source))

    def test_cryptography_and_third_party_are_rejected(self):
        violations = audit_python_stdlib_imports(
            "import cryptography\nimport requests\nfrom cryptography.hazmat import primitives\n"
        )
        self.assertEqual(3, len(violations))
        self.assertTrue(any("cryptography" in v for v in violations))
        self.assertTrue(any("requests" in v for v in violations))


if __name__ == "__main__":
    unittest.main()
