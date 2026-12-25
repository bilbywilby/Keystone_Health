"""Deterministic SHA-256 digest helper using Python standard library only."""

import hashlib


def sha256_hex(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()
