"""Tests for the stdlib-only Chaquopy crypto boundary."""

from __future__ import annotations

import hashlib
import unittest
from unittest.mock import patch

from src.crypto_boundary import (
    audit_python_stdlib_imports,
    verify_ed25519_spki,
    verify_sha256_hex,
)

RFC8032_T1_PUBLIC_KEY = bytes.fromhex(
    "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
)
RFC8032_T1_MESSAGE = b""
RFC8032_T1_SIGNATURE = bytes.fromhex(
    "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
    "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
)


class TestVerifySha256Hex(unittest.TestCase):
    def test_valid_lowercase_uppercase_and_whitespace_hex_passes(self) -> None:
        payload = b"keystone-vault-bundle-v1"
        digest = hashlib.sha256(payload).hexdigest()

        self.assertEqual(len(digest), 64)
        self.assertTrue(verify_sha256_hex(payload, digest))
        self.assertTrue(verify_sha256_hex(payload, f"  {digest.upper()} \n"))

    def test_rejects_modified_payload_wrong_length_and_non_hex(self) -> None:
        payload = b"keystone-vault-bundle-v1"
        digest = hashlib.sha256(payload).hexdigest()

        self.assertFalse(verify_sha256_hex(b"keystone-vault-bundle-v2", digest))
        self.assertFalse(verify_sha256_hex(payload, digest[:-1]))
        self.assertFalse(verify_sha256_hex(payload, digest + "0"))
        self.assertFalse(verify_sha256_hex(payload, "z" + digest[1:]))
        self.assertFalse(verify_sha256_hex(payload, ""))

    def test_calls_hmac_compare_digest_for_constant_time_check(self) -> None:
        payload = b"constant-time-check"
        digest = hashlib.sha256(payload).hexdigest()

        with patch(
            "src.crypto_boundary.hmac.compare_digest", return_value=True
        ) as mock_cmp:
            self.assertTrue(verify_sha256_hex(payload, digest))
            mock_cmp.assert_called_once()


class TestAuditPythonStdlibImports(unittest.TestCase):
    def test_allows_stdlib_and_relative_imports_only(self) -> None:
        code = (
            "import hashlib\n"
            "import hmac\n"
            "from pathlib import Path\n"
            "from . import local_helper\n"
        )
        self.assertEqual(audit_python_stdlib_imports(code, filename="pure.py"), [])

    def test_flags_cryptography_and_third_party_imports(self) -> None:
        code = (
            "import hashlib\n"
            "from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey\n"
            "import requests\n"
            "from third_party_pkg.mod import helper\n"
        )
        violations = audit_python_stdlib_imports(code, filename="vault_check.py")

        self.assertEqual(len(violations), 3)
        self.assertTrue(any("cryptography" in item for item in violations))
        self.assertTrue(any("requests" in item for item in violations))
        self.assertTrue(any("third_party_pkg.mod" in item for item in violations))


class TestVerifyEd25519SpkiBridgeBehavior(unittest.TestCase):
    def test_kotlin_true_returns_true_without_calling_fallback(self) -> None:
        fallback_calls: list[tuple[bytes, bytes, bytes]] = []

        def fake_kotlin_true(
            key: bytes, msg: bytes, sig: bytes, sdk_int: int | None
        ) -> bool:
            self.assertEqual(key, RFC8032_T1_PUBLIC_KEY)
            self.assertEqual(msg, RFC8032_T1_MESSAGE)
            self.assertEqual(sig, RFC8032_T1_SIGNATURE)
            self.assertEqual(sdk_int, 33)
            return True

        def fake_fallback(key: bytes, msg: bytes, sig: bytes) -> bool:
            fallback_calls.append((key, msg, sig))
            return False

        result = verify_ed25519_spki(
            RFC8032_T1_PUBLIC_KEY,
            RFC8032_T1_MESSAGE,
            RFC8032_T1_SIGNATURE,
            sdk_int=33,
            kotlin_verifier=fake_kotlin_true,
            rfc8032_fallback=fake_fallback,
        )

        self.assertTrue(result)
        self.assertEqual(fallback_calls, [])

    def test_kotlin_false_is_never_overridden_by_fallback(self) -> None:
        fallback_calls: list[tuple[bytes, bytes, bytes]] = []

        def fake_kotlin_false(
            key: bytes, msg: bytes, sig: bytes, sdk_int: int | None
        ) -> bool:
            return False

        def fake_fallback_true(key: bytes, msg: bytes, sig: bytes) -> bool:
            fallback_calls.append((key, msg, sig))
            return True

        result = verify_ed25519_spki(
            RFC8032_T1_PUBLIC_KEY,
            RFC8032_T1_MESSAGE,
            RFC8032_T1_SIGNATURE,
            sdk_int=32,
            kotlin_verifier=fake_kotlin_false,
            rfc8032_fallback=fake_fallback_true,
        )

        self.assertFalse(result)
        self.assertEqual(fallback_calls, [])

    def test_kotlin_bridge_exception_invokes_rfc8032_fallback(self) -> None:
        observed: list[tuple[bytes, bytes, bytes]] = []

        def broken_bridge(
            key: bytes, msg: bytes, sig: bytes, sdk_int: int | None
        ) -> bool:
            raise RuntimeError("JNI bridge unavailable")

        def rfc8032_verifier(key: bytes, msg: bytes, sig: bytes) -> bool:
            observed.append((key, msg, sig))
            return (
                key == RFC8032_T1_PUBLIC_KEY
                and msg == RFC8032_T1_MESSAGE
                and sig == RFC8032_T1_SIGNATURE
            )

        result = verify_ed25519_spki(
            RFC8032_T1_PUBLIC_KEY,
            RFC8032_T1_MESSAGE,
            RFC8032_T1_SIGNATURE,
            sdk_int=31,
            kotlin_verifier=broken_bridge,
            rfc8032_fallback=rfc8032_verifier,
        )

        self.assertTrue(result)
        self.assertEqual(
            observed,
            [(RFC8032_T1_PUBLIC_KEY, RFC8032_T1_MESSAGE, RFC8032_T1_SIGNATURE)],
        )

    def test_bridge_exception_without_fallback_fails_closed(self) -> None:
        def broken_bridge(
            key: bytes, msg: bytes, sig: bytes, sdk_int: int | None
        ) -> bool:
            raise OSError("Chaquopy runtime error")

        result = verify_ed25519_spki(
            RFC8032_T1_PUBLIC_KEY,
            RFC8032_T1_MESSAGE,
            RFC8032_T1_SIGNATURE,
            sdk_int=26,
            kotlin_verifier=broken_bridge,
            rfc8032_fallback=None,
        )

        self.assertFalse(result)


class TestEd25519BoundaryExtras(unittest.TestCase):
    def test_empty_key_or_signature_fails_without_calling_bridge(self) -> None:
        calls: list[tuple[bytes, bytes, bytes, int | None]] = []

        def bridge(
            key: bytes, msg: bytes, sig: bytes, sdk_int: int | None
        ) -> bool:
            calls.append((key, msg, sig, sdk_int))
            return True

        self.assertFalse(
            verify_ed25519_spki(b"", b"payload", b"sig", kotlin_verifier=bridge)
        )
        self.assertFalse(
            verify_ed25519_spki(b"key", b"payload", b"", kotlin_verifier=bridge)
        )
        self.assertEqual(calls, [])

    def test_absent_bridge_uses_fallback(self) -> None:
        with patch(
            "src.crypto_boundary._resolve_kotlin_bridge", return_value=None
        ):
            result = verify_ed25519_spki(
                RFC8032_T1_PUBLIC_KEY,
                RFC8032_T1_MESSAGE,
                RFC8032_T1_SIGNATURE,
                rfc8032_fallback=lambda key, msg, sig: True,
            )
        self.assertTrue(result)

    def test_absent_bridge_and_fallback_fails_closed(self) -> None:
        with patch(
            "src.crypto_boundary._resolve_kotlin_bridge", return_value=None
        ):
            self.assertFalse(
                verify_ed25519_spki(
                    RFC8032_T1_PUBLIC_KEY,
                    RFC8032_T1_MESSAGE,
                    RFC8032_T1_SIGNATURE,
                )
            )


if __name__ == "__main__":
    unittest.main()
