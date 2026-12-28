#!/usr/bin/env python3
"""
Adversarial EOB / Bill Sanitizer (Homoglyph & Zero-Width Scrubbing)
Pure Python stdlib: runs incoming OCR or CSV/HTML billing exports through
a strict NFKC + invisible-character scrubber before parsing codes or dollar
amounts, quarantining malformed rows instead of letting poisoned inputs
skew variance or statute-of-limitations checks.

Targets:
 * Unicode NFKC normalization (composes/combining chars)
 * Zero-width space (U+200B), zero-width non-joiner (U+200C), zero-width
   space variants, narrow no-break space (U+202F)
 * Homoglyph detection (confusable characters across scripts)
 * Quarantine of malformed rows with detailed error reporting
"""

import hashlib
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Category of sanitization action
SANITIZE_OK = "ok"
SANITIZE_QUARANTINED = "quarantined"
SANITIZE_REJECTED = "rejected"


@dataclass
class SanitizeResult:
    row_index: int
    original_text: str
    sanitized_text: str
    action: str  # SANITIZE_OK, SANITIZE_QUARANTINED, SANITIZE_REJECTED
    warnings: List[str]
    sha256_original: str
    sha256_sanitized: str


# Confusable character pairs (simplified - extends as needed)
HOMOGLYPH_PAIRS = {
    # Latin confusable with Cyrillic
    "a": "а", "c": "с", "e": "е", "o": "о", "p": "р", "y": "у",
    # Add more as needed
}

# Invisible / control characters to scrub
INVISIBLE_CHARACTERS = [
    (0x200B, "ZERO WIDTH SPACE"),
    (0x200C, "ZERO WIDTH NON-JOINER"),
    (0x200D, "ZERO WIDTH JOINER"),
    (0xFEFF, "ZERO WIDTH NO-BREAK SPACE"),
    (0x202F, "NARROW NO-BREAK SPACE"),
    (0x2060, "WORD JOINER"),
    (0x2061, "FUNCTION APPLICATION"),
    (0x2062, "INVISIBLE TIMES"),
    (0x2063, "INVISIBLE SEPARATOR"),
    (0x206A, "INHIBIT SYMMETRIC SWAPPING"),
    (0x206B, "ACTIVATE SYMMETRIC SWAPPING"),
    (0x206E, "NORMALIZATION TERMINATOR"),
    (0x206F, "TAG CHARACTER"),
]


def scrub_invisible_chars(text: str) -> Tuple[str, int]:
    """Remove invisible control characters from text, return count removed."""
    count = 0
    result = []
    for ch in text:
        code = ord(ch)
        removed = False
        for char_code, name in INVISIBLE_CHARACTERS:
            if code == char_code:
                count += 1
                removed = True
                break
        if not removed and code in (0x000A, 0x000D, 0x0009):
            # Keep horizontal tab, newline, carriage return
            result.append(ch)
        elif not removed and (code < 0x20 or code > 0x10FFFF):
            # Remove other control characters
            count += 1
            removed = True
        if not removed:
            result.append(ch)
    return "".join(result), count


def nfkc_normalize(text: str) -> str:
    """Apply NFC normalization (NFKC goes further by also compat decomposing)."""
    return unicodedata.normalize("NFKC", text)


def detect_homoglyphs(text: str) -> List[Dict[str, str]]:
    """Detect potential homoglyph substitutions in text.

    Only flags when mixed scripts are present (e.g. Latin + Cyrillic) or when a
    non-ASCII confusable character is seen. Plain ASCII-only text is not flagged.
    """
    normalized = nfkc_normalize(text)
    has_latin = any(("LATIN" in unicodedata.name(ch, "")) for ch in normalized if ch.isalpha())
    has_cyrillic = any(("CYRILLIC" in unicodedata.name(ch, "")) for ch in normalized if ch.isalpha())
    mixed_scripts = has_latin and has_cyrillic
    confusable_non_ascii = set(HOMOGLYPH_PAIRS.values())
    found: List[Dict[str, str]] = []
    for i, ch in enumerate(normalized):
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        if ch in confusable_non_ascii:
            # Non-ASCII confusable (e.g. Cyrillic 'а' lookalike)
            latin = next((k for k, v in HOMOGLYPH_PAIRS.items() if v == ch), "?")
            found.append({
                "position": i,
                "original": ch,
                "confusable_with": latin,
                "code_point": hex(ord(ch)),
                "script": name.split()[0] if name else "UNKNOWN",
            })
        elif mixed_scripts and ch.lower() in HOMOGLYPH_PAIRS and "LATIN" in name:
            # ASCII Latin char in a mixed-script string: suspicious context
            found.append({
                "position": i,
                "original": ch,
                "confusable_with": HOMOGLYPH_PAIRS[ch.lower()],
                "code_point": hex(ord(ch)),
                "script": "LATIN",
            })
    return found


def sanitize_text(text: str) -> SanitizeResult:
    """Main sanitization entry point."""
    # Step 1: Compute SHA-256 of original before any modification
    sha256_original = hashlib.sha256(text.encode("utf-8")).hexdigest()
    
    # Step 2: Apply NFKC normalization
    normalized = nfkc_normalize(text)
    
    # Step 3: Scrub invisible characters
    cleaned, invisible_count = scrub_invisible_chars(normalized)
    
    # Step 4: Detect homoglyphs
    homoglyphs = detect_homoglyphs(cleaned)
    
    # Step 5: Determine action
    warnings = []
    action = SANITIZE_OK
    
    if invisible_count > 0:
        warnings.append(f"{invisible_count} invisible character(s) removed")
    
    if homoglyphs:
        warning_detail = "; ".join(
            f"pos {h['position']}: {h['original']}↔{h.get('confusable_with', h.get('confusable','?'))}" 
            for h in homoglyphs
        )
        warnings.append(f"Potential homoglyph substitution(s): {warning_detail}")
        if action != SANITIZE_REJECTED:
            action = SANITIZE_QUARANTINED
    
    # If too many warnings or critical issues, reject
    if len(warnings) > 5:
        action = SANITIZE_REJECTED
        warnings.append("Row rejected: excessive sanitization warnings")
    
    sha256_sanitized = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
    
    return SanitizeResult(
        row_index=0,  # Will be set by caller
        original_text=text,
        sanitized_text=cleaned,
        action=action,
        warnings=warnings,
        sha256_original=sha256_original,
        sha256_sanitized=sha256_sanitized,
    )


def sanitize_eob_csv(csv_text: str, quarantine_path: Path | None = None) -> List[SanitizeResult]:
    """Process a CSV EOB/boarding export, quarantining malformed rows."""
    results = []
    lines = csv_text.splitlines()
    
    for idx, line in enumerate(lines):
        # Skip empty lines
        if not line.strip():
            continue
        
        result = sanitize_text(line)
        result.row_index = idx
        results.append(result)
        
        # If quarantined or rejected, write to quarantine file
        if result.action in (SANITIZE_QUARANTINED, SANITIZE_REJECTED):
            if quarantine_path:
                with open(quarantine_path, "a", encoding="utf-8") as q:
                    q.write(f"=== Row {idx} ===\n")
                    q.write(f"Original: {result.original_text}\n")
                    q.write(f"Sanitized: {result.sanitized_text}\n")
                    q.write(f"Action: {result.action}\n")
                    q.write(f"Warnings: {'; '.join(result.warnings)}\n")
                    q.write(f"SHA256 Original: {result.sha256_original}\n")
                    q.write(f"SHA256 Sanitized: {result.sha256_sanitized}\n\n")
    
    return results


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print("Usage: sanitize_eob.py <input_file> [quarantine_file]")
        print("  Processes a single file (CSV, plain text, or JSON).")
        print("  If quarantine_file provided, malformed rows are written there.")
        sys.exit(0 if len(sys.argv) > 1 else 1)
    
    input_path = Path(sys.argv[1])
    if not input_path.exists():
        print(f"Error: Input file not found: {input_path}")
        sys.exit(1)
    
    quarantine_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    
    # Read input
    with open(input_path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
    
    # Process
    if input_path.suffix.lower() == ".csv" or content.count("\n") > 5:
        # Likely multi-line CSV
        results = sanitize_eob_csv(content, quarantine_path)
    else:
        # Single-line text / EOB
        result = sanitize_text(content)
        result.row_index = 0
        results = [result]
        
        # Write quarantine if needed
        if quarantine_path and result.action != SANITIZE_OK:
            with open(quarantine_path, "w", encoding="utf-8") as q:
                q.write(f"=== Row 0 ===\n")
                q.write(f"Original: {result.original_text}\n")
                q.write(f"Sanitized: {result.sanitized_text}\n")
                q.write(f"Action: {result.action}\n")
                q.write(f"Warnings: {'; '.join(result.warnings)}\n")
                q.write(f"SHA256 Original: {result.sha256_original}\n")
                q.write(f"SHA256 Sanitized: {result.sha256_sanitized}\n")
    
    # Summary
    ok_count = sum(1 for r in results if r.action == SANITIZE_OK)
    quarantined_count = sum(1 for r in results if r.action == SANITIZE_QUARANTINED)
    rejected_count = sum(1 for r in results if r.action == SANITIZE_REJECTED)
    
    print(f"Sanitization Summary for: {input_path.name}")
    print(f"  OK:        {ok_count}")
    print(f"  Quarantined: {quarantined_count}")
    print(f"  Rejected: {rejected_count}")
    
    if results:
        first = results[0]
        print(f"\nFirst row action: {first.action}")
        print(f"  Original SHA-256: {first.sha256_original}")
        print(f"  Sanitized SHA-256: {first.sha256_sanitized}")
        if first.warnings:
            print(f"  Warnings: {'; '.join(first.warnings)}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
