"""OCR/Unicode canary utility (stdlib-only).

Flags suspicious Unicode/OCR artifacts (zero-width, bidi controls, NFKC drift)
for fail-closed review. This normalizes/flags; it does not claim perfect OCR.
"""
from __future__ import annotations

import unicodedata
from typing import Any

ZERO_WIDTH = {
    "\u200b", "\u200c", "\u200d", "\u200e", "\u200f",
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
    "\u2066", "\u2067", "\u2068", "\u2069",
    "\ufeff",
}

SUSPICIOUS_CATEGORIES = {"Cf", "Cc"}


def scan_ocr_text(raw: str) -> dict[str, Any]:
    """Return normalized text + flags. Fail-closed: callers should quarantine when flags present."""
    if not isinstance(raw, str):
        raise TypeError("raw must be str")
    findings: list[str] = []
    cleaned_chars: list[str] = []
    zero_width_count = 0
    control_count = 0
    for ch in raw:
        if ch in ZERO_WIDTH:
            zero_width_count += 1
            continue
        cat = unicodedata.category(ch)
        if cat in SUSPICIOUS_CATEGORIES and ch not in ("\n", "\r", "\t"):
            control_count += 1
            continue
        cleaned_chars.append(ch)
    cleaned = "".join(cleaned_chars)
    normalized = unicodedata.normalize("NFKC", cleaned)
    if zero_width_count:
        findings.append("ZERO_WIDTH_STRIPPED")
    if control_count:
        findings.append("CONTROL_CHAR_STRIPPED")
    if normalized != cleaned:
        findings.append("NFKC_NORMALIZED")
    # simple confusable/homoglyph canary: mixed scripts in tokens containing digits
    for token in normalized.split():
        has_digit = any(c.isdigit() for c in token)
        has_alpha = any(c.isalpha() for c in token)
        if has_digit and has_alpha:
            scripts = {unicodedata.name(c, "").split()[0] for c in token if c.isalpha()}
            if len(scripts) > 1:
                findings.append("MIXED_SCRIPT_ALNUM_TOKEN")
                break
    return {
        "ok": len(findings) == 0,
        "normalized": normalized,
        "findings": sorted(set(findings)),
        "zero_width_count": zero_width_count,
        "control_count": control_count,
        "changed": normalized != raw,
    }
