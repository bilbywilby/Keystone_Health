"""Unit tests for homoglyph/confusable detection and vague-rationale normalization."""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.engine import ForensicAuditEngine
from med_audit.models import RawClaimInput
from med_audit.text_security import (
    CONFUSABLE_MAP,
    confusable_skeleton,
    detect_homoglyphs,
    normalize_rationale,
    rationale_is_vague,
)


class TestTextSecurity(unittest.TestCase):
    def test_confusable_map_has_28_entries(self) -> None:
        self.assertEqual(len(CONFUSABLE_MAP), 28)
        # Verify exact script breakdown: 10 Cyrillic, 10 Greek, 4 Armenian, 4 Georgian
        cyrillic = sum(1 for c in CONFUSABLE_MAP if "\u0400" <= c <= "\u04ff")
        greek = sum(1 for c in CONFUSABLE_MAP if "\u0370" <= c <= "\u03ff")
        armenian = sum(1 for c in CONFUSABLE_MAP if "\u0530" <= c <= "\u058f")
        georgian = sum(1 for c in CONFUSABLE_MAP if "\u10a0" <= c <= "\u10ff")
        self.assertEqual((cyrillic, greek, armenian, georgian), (10, 10, 4, 4))

    def test_none_and_invisible_format_chars_and_punctuation(self) -> None:
        self.assertTrue(rationale_is_vague(None))  # type: ignore[arg-type]
        self.assertEqual(detect_homoglyphs(None), [])  # type: ignore[arg-type]
        for text in (
            "O\u00adTHER",
            "O\u200bTHER",
            "O\u200eTHER",
            "\ufeffN/A",
            "t.b.d.",
            "other - see notes",
            "---",
        ):
            self.assertTrue(rationale_is_vague(text), f"Expected vague: {text!r}")

    def test_nfd_and_independent_paths(self) -> None:
        # Decomposed NFD Latin + combining accent still resolves in confusable_skeleton
        nfd_text = "o\u0301ther"
        self.assertEqual(confusable_skeleton(nfd_text), "other")
        self.assertTrue(rationale_is_vague(nfd_text))

    def test_vague_placeholders_and_homoglyphs_rejected(self) -> None:
        vague_samples = [
            "OTHER",
            "  OTHER  ",
            "O\u200bTHER",
            "\uff2e\uff0f\uff21",  # Fullwidth N/A
            "\u041e\u0422\u041d\u0415\u0420",  # Cyrillic О Т Н Е Р -> O T H E P (wait: test exact О Т Н Е R)
            "\u041eTH\u0415R",  # Cyrillic О and Е
            "\u039fTH\u0395R",  # Greek Ο and Ε
            "\u0585ther",  # Armenian օ in "other"
            "n\u0585\u0578e",  # Armenian օ and ո in "none"
            "\u10d0tt\u10d0ched",  # Georgian ა in "attached"
            "see attached",
            "9999",
            "",
        ]
        # Remove the Cyrillic Р->P one that maps to OTHEP and test exact Cyrillic+Latin
        vague_samples[4] = "\u041e\u0422H\u0415R"
        for text in vague_samples:
            self.assertTrue(rationale_is_vague(text), f"Expected vague: {text!r}")

    def test_legitimate_rationales_accepted(self) -> None:
        legit = [
            "CPT 99213 bundled",
            "No prior auth",
            "Denied: services not medically necessary per policy PA-40 section 12(b)",
            "Bundled into global surgical period per NCCI edit (modifier not allowed)",
        ]
        for text in legit:
            self.assertFalse(rationale_is_vague(text), f"Unexpected vague: {text!r}")
            self.assertEqual(detect_homoglyphs(text), [])

    def test_detect_homoglyphs_and_engine_rule(self) -> None:
        spoofed = "\u0585ther"  # Armenian օ + ther
        hits = detect_homoglyphs(spoofed)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["codepoint"], "U+0585")
        self.assertEqual(hits[0]["lookalike"], "o")
        self.assertEqual(confusable_skeleton(spoofed), "other")
        self.assertEqual(normalize_rationale("\uff2e\uff0f\uff21"), "n a")

        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="HOMOGLYPH-1",
            audit_date=date(2026, 12, 7),
            state="PA",
            denial_rationale_text="\u041eTH\u0415R",
        )
        report, _ = engine.audit(raw)
        rule_ids = {f.rule_id for f in report.findings}
        self.assertIn("rationale_homoglyph_spoofing", rule_ids)
        self.assertIn("rationale_vague_placeholder", rule_ids)


if __name__ == "__main__":
    unittest.main()
