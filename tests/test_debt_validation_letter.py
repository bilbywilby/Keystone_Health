"""Tests for the factual debt-validation letter generator."""

from __future__ import annotations

import json
import re
import unittest
from datetime import date
from pathlib import Path

from src.debt_validation_letter import (
    lint_letter,
    render_debt_validation_letter,
)
from src.fdcpa_rules import ValidationNotice

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def load_fixture(name: str) -> ValidationNotice:
    payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return ValidationNotice.from_dict(payload)


class DebtValidationLetterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.notice = load_fixture("valid_reg_f_notice.json")
        self.letter = render_debt_validation_letter(
            self.notice,
            reference_id="ACCT-001",
            letter_date=date(2026, 12, 13),
            dispute_date=date(2026, 12, 1),
        )

    def test_contains_required_sections_and_identifiers(self) -> None:
        for needle in (
            "Example Recovery Services",
            "PO Box 100",
            "Sample Consumer",
            "Reference / Account ID: ACCT-001",
            "Notice Date: 2026-11-01",
            "Receipt Date: 2026-11-05",
            "15 U.S.C. § 1692g(b)",
            "12 CFR § 1006.34",
            "itemization date (2026-01-15)",
            "$1,200.00",
            "15 U.S.C. § 1692g(a)(5)",
            "consumer reporting agencies",
            "42 Pa.C.S. § 5525(a)",
            "does not acknowledge the validity of the debt",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.letter)

    def test_is_deterministic(self) -> None:
        again = render_debt_validation_letter(
            self.notice,
            reference_id="ACCT-001",
            letter_date=date(2026, 12, 13),
            dispute_date=date(2026, 12, 1),
        )
        self.assertEqual(self.letter, again)

    def test_passes_language_gate(self) -> None:
        self.assertEqual(lint_letter(self.letter), [])

    def test_does_not_threaten_litigation(self) -> None:
        for word in ("lawsuit", "litigation", "attorney", "court", "sue"):
            with self.subTest(word=word):
                self.assertIsNone(
                    re.search(rf"\b{word}\b", self.letter, flags=re.IGNORECASE)
                )

    def test_missing_fields_render_explicit_placeholders(self) -> None:
        letter = render_debt_validation_letter(
            ValidationNotice(), letter_date=date(2026, 12, 13)
        )
        self.assertIn("[not stated]", letter)
        self.assertIn("[address not stated]", letter)
        self.assertIn("[not provided]", letter)


if __name__ == "__main__":
    unittest.main()
