#!/usr/bin/env python3
"""Stdlib-only crypto boundary for a zero-permission Android vault.

Separates three verification responsibilities:

* **Hash integrity** -- lowercase SHA-256 hex compared in constant time with
  :func:`hmac.compare_digest` (equivalent to Kotlin ``MessageDigest.isEqual``).
* **Signature authenticity** -- Ed25519 X.509 SPKI verification delegated to
  the Kotlin/Android verifier across the Chaquopy bridge; a pure-Python
  RFC 8032 fallback is used only if the bridge raises, never to override a
  Kotlin ``False``.
* **Python purity** -- an AST gate that rejects ``cryptography`` and any
  non-stdlib runtime import (Chaquopy's ``java`` platform module is the one
  explicit exception).

No ``cryptography`` import, no third-party wheels, no network access.
This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import ast
import hashlib
import hmac
import importlib
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

PLATFORM_MODULES: frozenset[str] = frozenset({"java"})
_HEX_CHARS: frozenset[str] = frozenset("0123456789abcdef")
_SHA256_HEX_LENGTH = 64


def sha256_hex(payload: bytes) -> str:
    """Compute the lowercase 64-character hex SHA-256 digest of ``payload``."""
    return hashlib.sha256(payload).hexdigest()


def verify_sha256_hex(payload: bytes, expected_hex: str) -> bool:
    """Verify ``payload`` against a lowercase hex SHA-256 digest in constant time.

    This proves payload integrity only; it says nothing about signer identity.
    """
    normalized = expected_hex.strip().lower()
    if len(normalized) != _SHA256_HEX_LENGTH or any(
        ch not in _HEX_CHARS for ch in normalized
    ):
        return False
    actual = sha256_hex(payload)
    return hmac.compare_digest(actual.encode("ascii"), normalized.encode("ascii"))


def _resolve_kotlin_bridge() -> (
    Callable[[bytes, bytes, bytes, int | None], bool] | None
):
    """Return a Chaquopy bridge to ``VaultBundleVerifier`` or ``None`` off-device."""
    try:
        from java import jarray, jbyte  # type: ignore[import-not-found]

        verifier_module = importlib.import_module("security.vault")
        kotlin_verifier = verifier_module.VaultBundleVerifier
    except Exception:
        return None

    def _invoke(
        key_bytes: bytes,
        message_bytes: bytes,
        signature_bytes: bytes,
        api_level: int | None,
    ) -> bool:
        key_array = jarray(jbyte)(key_bytes)
        message_array = jarray(jbyte)(message_bytes)
        signature_array = jarray(jbyte)(signature_bytes)
        if api_level is None:
            return bool(
                kotlin_verifier.verifyEd25519Spki(
                    key_array, message_array, signature_array
                )
            )
        return bool(
            kotlin_verifier.verifyEd25519Spki(
                key_array, message_array, signature_array, int(api_level)
            )
        )

    return _invoke


def verify_ed25519_spki(
    spki_der: bytes,
    payload: bytes,
    signature: bytes,
    *,
    sdk_int: int | None = None,
    kotlin_verifier: Callable[[bytes, bytes, bytes, int | None], bool] | None = None,
    rfc8032_fallback: Callable[[bytes, bytes, bytes], bool] | None = None,
) -> bool:
    """Verify an Ed25519 SPKI signature via Kotlin first, fallback only on bridge error.

    A Kotlin ``False`` is returned immediately and is never overridden by the
    fallback.  The fallback runs only when invoking the bridge raises.
    """
    if not spki_der or not signature:
        return False

    bridge_fn = kotlin_verifier
    if bridge_fn is None:
        bridge_fn = _resolve_kotlin_bridge()

    if bridge_fn is not None:
        try:
            return bool(bridge_fn(spki_der, payload, signature, sdk_int))
        except Exception:
            if rfc8032_fallback is None:
                return False
            return bool(rfc8032_fallback(spki_der, payload, signature))

    if rfc8032_fallback is not None:
        return bool(rfc8032_fallback(spki_der, payload, signature))
    return False


def audit_python_stdlib_imports(
    source_code: str,
    filename: str = "<module>",
    allowed_modules: Iterable[str] = PLATFORM_MODULES,
) -> list[str]:
    """Return disallowed imports found in Chaquopy Python source.

    ``cryptography`` is always rejected.  ``allowed_modules`` covers platform
    modules that are not part of ``sys.stdlib_module_names`` (``java``).
    """
    tree = ast.parse(source_code, filename=filename)
    permitted = set(sys.stdlib_module_names) | {
        item.strip() for item in allowed_modules if item.strip()
    }
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                if top == "cryptography" or top not in permitted:
                    violations.append(
                        f"{filename}:{node.lineno}: disallowed import '{alias.name}'"
                    )
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            top = node.module.split(".", 1)[0]
            if top == "cryptography" or top not in permitted:
                violations.append(
                    f"{filename}:{node.lineno}: disallowed import from '{node.module}'"
                )

    return violations


def audit_python_file(
    python_file: str | Path,
    allowed_modules: Iterable[str] = PLATFORM_MODULES,
) -> list[str]:
    """Audit one Python file on disk for stdlib-purity violations."""
    path = Path(python_file)
    return audit_python_stdlib_imports(
        path.read_text(encoding="utf-8"),
        filename=str(path),
        allowed_modules=allowed_modules,
    )
