"""PII redaction, salted HMAC pseudonymization, fail‑closed quarantine (stdlib‑only)."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from typing import Any


def normalize_pii(value: str) -> str:
    """NFKC normalisation, strip punctuation, case‑fold, collapse whitespace."""
    import unicodedata  # stdlib
    value = unicodedata.normalize("NFKC", value)
    value = re.sub(r"[\s\-]+", " ", value).strip()
    value = value.lower()
    return value


def hmac_token(value: str, key: str, salt: str | None = None) -> str:
    """Domain‑separated HMAC‑SHA‑256 token."""
    if salt is None:
        salt = "keystone-audit-v1"
    msg = f"{salt}:{value}".encode("utf-8")
    return hmac.new(key.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def is_pii(value: str, key: str | None = None) -> bool:
    """Heuristic PII detector – returns True if value looks like SSN, phone, or email."""
    if not value:
        return False
    raw = str(value).strip()
    v = normalize_pii(raw)
    # SSN-like: 3-2-4 digits (accept dash or space separators)
    if re.fullmatch(r"\d{3}[ -]?\d{2}[ -]?\d{4}", raw):
        return True
    # Phone-like: 10 digits after cleaning
    digits = re.sub(r"\D", "", v)
    if len(digits) == 10:
        return True
    # Email-like: contains @ and a dot
    if "@" in v and "." in v.split("@", 1)[1]:
        return True
    return False


def quarantine(path: str, reason: str) -> None:
    """Move a file to .quarantine/ sub‑folder; raise if the folder cannot be created."""
    p = Path(path)
    qdir = p.parent / ".quarantine"
    qdir.mkdir(parents=True, exist_ok=True)
    p.rename(qdir / p.name)
    # Optionally write a receipt
    (qdir / f"{p.name}.reason").write_text(reason, encoding="utf-8")