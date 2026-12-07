"""Homoglyph / confusable detection and vague-rationale normalization."""

from __future__ import annotations

import re
import unicodedata
from typing import Any


# 28-entry high-risk confusable map across Cyrillic (10), Greek (10), Armenian (4), Georgian (4).
# Used strictly for detection/skeleton comparison (UTS #39), never chained with NFKC remapping.
CONFUSABLE_MAP: dict[str, str] = {
    # Cyrillic (10)
    "\u0410": "A",  # А
    "\u0415": "E",  # Е
    "\u041e": "O",  # О
    "\u0420": "P",  # Р
    "\u0421": "C",  # С
    "\u0422": "T",  # Т
    "\u0430": "a",  # а
    "\u0435": "e",  # е
    "\u043e": "o",  # о
    "\u0441": "c",  # с
    # Greek (10)
    "\u0391": "A",  # Α
    "\u0392": "B",  # Β
    "\u0395": "E",  # Ε
    "\u0397": "H",  # Η
    "\u0399": "I",  # Ι
    "\u039a": "K",  # Κ
    "\u039c": "M",  # Μ
    "\u039d": "N",  # Ν
    "\u039f": "O",  # Ο
    "\u03a4": "T",  # Τ
    # Armenian (4 — whole-script confusable risk)
    "\u0585": "o",  # օ
    "\u0578": "n",  # ո
    "\u0570": "h",  # հ
    "\u0581": "g",  # ց
    # Georgian (4)
    "\u10d0": "a",  # ა
    "\u10d4": "e",  # ე
    "\u10d8": "i",  # ი
    "\u10da": "l",  # ლ
}

ZERO_WIDTH_CHARS = (
    "\u00ad",  # soft hyphen
    "\u200b",  # zero-width space
    "\u200c",  # zero-width non-joiner
    "\u200d",  # zero-width joiner
    "\u200e",  # left-to-right mark
    "\u200f",  # right-to-left mark
    "\ufeff",  # BOM / zero-width no-break space
)

VAGUE_TOKENS = frozenset(
    """
    other others misc miscellaneous none na unknown various pending review
    denied reject rejected deny xx 9999 999 0000 tbd see notes per policy
    attached notapplicable n a above
    """.split()
)


def strip_zero_width(text: str) -> str:
    """Remove zero-width and BOM characters from text."""
    out = text or ""
    for ch in ZERO_WIDTH_CHARS:
        out = out.replace(ch, "")
    return out


def _fold_alnum(text: str) -> str:
    """Collapse dotted single-letter acronyms (e.g. t.b.d. -> tbd) and punctuation."""
    lowered = text.lower()
    collapsed_acronyms = re.sub(r"(?<=\b[a-z])\.(?=[a-z]\b)", "", lowered)
    alnum = re.sub(r"[^0-9a-z ]+", " ", collapsed_acronyms)
    return re.sub(r"\s+", " ", alnum).strip()


def normalize_rationale(text: str) -> str:
    """NFKC-normalize, strip zero-width chars, and collapse punctuation before length/token checks."""
    cleaned = strip_zero_width(unicodedata.normalize("NFKC", text or ""))
    return _fold_alnum(cleaned)


def confusable_skeleton(text: str) -> str:
    """Compute a UTS #39-style detection skeleton without chaining NFKC + confusable remapping."""
    stripped = strip_zero_width(text or "")
    decomposed = unicodedata.normalize("NFD", stripped)
    no_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    mapped = "".join(CONFUSABLE_MAP.get(ch, ch) for ch in no_marks)
    return _fold_alnum(mapped)


def detect_homoglyphs(text: str) -> list[dict[str, Any]]:
    """Detect non-Latin confusable characters present in `text`."""
    hits: list[dict[str, Any]] = []
    for idx, ch in enumerate(text or ""):
        if ch in CONFUSABLE_MAP:
            hits.append(
                {
                    "index": idx,
                    "char": ch,
                    "codepoint": f"U+{ord(ch):04X}",
                    "unicode_name": unicodedata.name(ch, "UNKNOWN"),
                    "lookalike": CONFUSABLE_MAP[ch],
                }
            )
    return hits


def rationale_is_vague(text: str, min_len: int = 5) -> bool:
    """Return True if denial rationale is empty, too short, or composed solely of vague tokens.

    Checks both the NFKC-normalized form and the confusable detection skeleton independently.
    """
    for candidate in (normalize_rationale(text), confusable_skeleton(text)):
        if len(candidate) < min_len:
            return True
        words = candidate.split()
        if all(w in VAGUE_TOKENS or w.isdigit() for w in words):
            return True
    return False
