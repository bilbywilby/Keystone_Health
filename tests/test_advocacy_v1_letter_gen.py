"""Three-layer tests for the deterministic advocacy letter generator.

Layer 1 covers context validation and Decimal/date normalization.
Layer 2 covers redaction, payload building, and the CLI write path.
Layer 3 covers determinism, output structure, and non-leaking errors.
"""

from __future__ import annotations

import io
import json
import os
import stat
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from unittest import mock

from src.advocacy_v1_letter_gen import (
    AdvocacyLetterError,
    LetterContext,
    build_letter_payload,
    context_from_mapping,
    main,
    render_advocacy_letter,
)


def make_context(**overrides: object) -> LetterContext:
    values: dict[str, object] = {
        "case_id": "CASE-2026-001",
        "recipient_name": "Claims Review Unit",
        "date_of_service": date(2026, 3, 15),
        "billed_amount": Decimal("1250.50"),
        "allowed_or_paid_amount": Decimal("425.25"),
        "statute_citations": ("45 CFR 149",),
        "summary_notes": "",
    }
    values.update(overrides)
    return LetterContext(**values)  # type: ignore[arg-type]


def valid_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "case_id": "CASE-2026-010",
        "recipient_name": "Claims Review Unit",
        "date_of_service": "2026-03-15",
        "billed_amount": "1250.50",
        "allowed_or_paid_amount": "425.25",
        "statute_citations": ["45 CFR 149", "42 U.S.C. 300gg-111"],
        "summary_notes": "Disputed out-of-network facility charge",
    }
    payload.update(overrides)
    return payload


class TestLetterContextUnit(unittest.TestCase):
    """Layer 1: validation, rounding, and normalization invariants."""

    def test_quantizes_amounts_and_computes_variance(self) -> None:
        ctx = make_context(
            billed_amount=Decimal("1250.5"),
            allowed_or_paid_amount=Decimal("425.25"),
        )
        self.assertEqual(ctx.billed_amount, Decimal("1250.50"))
        self.assertEqual(ctx.allowed_or_paid_amount, Decimal("425.25"))
        self.assertEqual(ctx.variance_amount, Decimal("825.25"))

    def test_rounds_half_up_to_cents(self) -> None:
        ctx = make_context(
            billed_amount=Decimal("10.005"),
            allowed_or_paid_amount=Decimal("0.004"),
        )
        self.assertEqual(ctx.billed_amount, Decimal("10.01"))
        self.assertEqual(ctx.allowed_or_paid_amount, Decimal("0.00"))

    def test_accepts_int_and_numeric_string_amounts(self) -> None:
        ctx = make_context(billed_amount=100, allowed_or_paid_amount="25.5")
        self.assertEqual(ctx.billed_amount, Decimal("100.00"))
        self.assertEqual(ctx.allowed_or_paid_amount, Decimal("25.50"))

    def test_variance_is_signed_for_overpayment(self) -> None:
        ctx = make_context(
            billed_amount=Decimal("100.00"),
            allowed_or_paid_amount=Decimal("150.00"),
        )
        self.assertEqual(ctx.variance_amount, Decimal("-50.00"))

    def test_normalizes_whitespace_and_deduplicates_citations(self) -> None:
        ctx = make_context(
            case_id="  CASE-1  ",
            recipient_name="  Reviewer  ",
            statute_citations=(" 45 CFR 149 ", "45 CFR 149", "42 U.S.C. 300gg-111"),
            summary_notes="  note  ",
        )
        self.assertEqual(ctx.case_id, "CASE-1")
        self.assertEqual(ctx.recipient_name, "Reviewer")
        self.assertEqual(
            ctx.statute_citations, ("45 CFR 149", "42 U.S.C. 300gg-111")
        )
        self.assertEqual(ctx.summary_notes, "note")

    def test_rejects_invalid_context_fields(self) -> None:
        cases = {
            "empty case id": {"case_id": ""},
            "whitespace recipient": {"recipient_name": "   "},
            "negative billed": {"billed_amount": Decimal("-1.00")},
            "negative allowed": {"allowed_or_paid_amount": Decimal("-0.01")},
            "nan": {"billed_amount": Decimal("NaN")},
            "infinity": {"billed_amount": Decimal("Infinity")},
            "boolean": {"billed_amount": True},
            "malformed decimal": {"billed_amount": "not-a-number"},
            "string date": {"date_of_service": "2026-01-10"},
            "datetime": {"date_of_service": datetime(2026, 1, 10, 12, 0)},
            "string citations": {"statute_citations": "45 CFR 149"},
            "empty citation": {"statute_citations": ("45 CFR 149", "  ")},
            "non-string notes": {"summary_notes": 123},
        }
        for label, overrides in cases.items():
            with self.subTest(label):
                with self.assertRaises(AdvocacyLetterError):
                    make_context(**overrides)


class TestAdvocacyLetterIntegration(unittest.TestCase):
    """Layer 2: redaction, payload building, and the CLI boundary."""

    def test_redacts_sensitive_fields_while_preserving_ledger_math(self) -> None:
        ctx = make_context(
            case_id="CASE-2026-002",
            recipient_name="Jane Doe - Member ID 998877",
            date_of_service=date(2026, 5, 1),
            billed_amount=Decimal("900.00"),
            allowed_or_paid_amount=Decimal("300.00"),
            statute_citations=("42 U.S.C. 300gg-111",),
            summary_notes="Disputed out-of-network facility charge",
        )
        rendered = render_advocacy_letter(
            ctx,
            redact=lambda text: (
                "[REDACTED]" if "Jane Doe" in text or "998877" in text else text
            ),
        )
        self.assertIn("[REDACTED]", rendered)
        self.assertNotIn("Jane Doe", rendered)
        self.assertNotIn("998877", rendered)
        self.assertIn("Calculated Variance: $600.00", rendered)
        self.assertIn("Statutory Citations: 42 U.S.C. 300gg-111", rendered)

    def test_payload_is_normalized_and_machine_readable(self) -> None:
        payload = build_letter_payload(make_context())
        self.assertEqual(payload["case_id"], "CASE-2026-001")
        self.assertEqual(payload["date_of_service"], "2026-03-15")
        self.assertEqual(payload["billed_amount"], "1250.50")
        self.assertEqual(payload["allowed_or_paid_amount"], "425.25")
        self.assertEqual(payload["variance_amount"], "825.25")
        self.assertEqual(payload["statute_citations"], ["45 CFR 149"])
        self.assertEqual(payload["summary_notes"], "")
        self.assertIsInstance(payload["disclaimer"], str)
        json.dumps(payload)  # must stay JSON-serializable

    def test_payload_sanitizer_is_applied_to_free_text(self) -> None:
        ctx = make_context(
            recipient_name="Jane Doe",
            summary_notes="Member 998877 called",
        )
        payload = build_letter_payload(
            ctx, sanitizer=lambda text: text.replace("Jane Doe", "[NAME]").replace("998877", "[ID]")
        )
        self.assertEqual(payload["recipient_name"], "[NAME]")
        self.assertEqual(payload["summary_notes"], "Member [ID] called")
        self.assertEqual(payload["billed_amount"], "1250.50")

    def test_context_from_mapping_accepts_valid_payload(self) -> None:
        ctx = context_from_mapping(valid_payload())
        self.assertEqual(ctx.case_id, "CASE-2026-010")
        self.assertEqual(ctx.date_of_service, date(2026, 3, 15))
        self.assertEqual(
            ctx.statute_citations, ("45 CFR 149", "42 U.S.C. 300gg-111")
        )

    def test_context_from_mapping_rejects_missing_and_unknown_fields(self) -> None:
        with self.assertRaises(AdvocacyLetterError):
            context_from_mapping({"case_id": "CASE-1"})
        with self.assertRaises(AdvocacyLetterError):
            context_from_mapping(valid_payload(patient_name="Jane Doe"))

    def test_context_from_mapping_rejects_non_canonical_dates(self) -> None:
        for bad_date in ("2026-1-5", "20260105", "not-a-date", 20260315):
            with self.subTest(bad_date):
                with self.assertRaises(AdvocacyLetterError):
                    context_from_mapping(valid_payload(date_of_service=bad_date))

    def test_cli_reads_stdin_and_emits_letter(self) -> None:
        # Empty stdin fails closed with exit code 2 rather than raising.
        with mock.patch("sys.stdin", io.StringIO("")):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main([]), 2)

        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(json.dumps(valid_payload()))):
            with redirect_stdout(out):
                code = main([])
        self.assertEqual(code, 0)
        self.assertIn("Case Reference: CASE-2026-010", out.getvalue())

    def test_cli_writes_private_file_atomically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "context.json"
            source.write_text(json.dumps(valid_payload()), encoding="utf-8")
            target = root / "nested" / "letter.json"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = main(
                    ["--input", str(source), "--output", str(target), "--payload"]
                )
            self.assertEqual(code, 0)
            self.assertTrue(target.is_file())
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            decoded = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(decoded["case_id"], "CASE-2026-010")
            self.assertEqual(decoded["variance_amount"], "825.25")

    def test_cli_rejects_symlinked_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "context.json"
            source.write_text(json.dumps(valid_payload()), encoding="utf-8")
            real_target = root / "real.txt"
            real_target.write_text("unchanged", encoding="utf-8")
            link = root / "link.txt"
            os.symlink(real_target, link)
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = main(["--input", str(source), "--output", str(link)])
            self.assertEqual(code, 2)
            self.assertEqual(real_target.read_text(encoding="utf-8"), "unchanged")

    def test_cli_fails_closed_on_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "broken.json"
            source.write_text("{not json", encoding="utf-8")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = main(["--input", str(source)])
            self.assertEqual(code, 2)


class TestAdvocacyLetterContract(unittest.TestCase):
    """Layer 3: determinism, output contract, and non-leaking errors."""

    def test_output_is_deterministic_and_includes_required_sections(self) -> None:
        ctx = make_context(
            case_id="CASE-2026-003",
            recipient_name="Billing Compliance",
            date_of_service=date(2026, 6, 12),
            billed_amount=Decimal("500.00"),
            allowed_or_paid_amount=Decimal("200.00"),
            statute_citations=("42 Pa.C.S. 5525(a)",),
        )
        first = render_advocacy_letter(ctx)
        second = render_advocacy_letter(ctx)
        self.assertEqual(first, second)
        self.assertIn("Case Reference: CASE-2026-003", first)
        self.assertIn("Statutory Citations: 42 Pa.C.S. 5525(a)", first)
        self.assertIn("Date of Service: 2026-06-12", first)
        self.assertIn("Calculated Variance: $300.00", first)

    def test_every_rendered_line_is_non_empty(self) -> None:
        rendered = render_advocacy_letter(make_context())
        self.assertTrue(rendered.endswith("\n"))
        lines = rendered.splitlines()
        self.assertGreaterEqual(len(lines), 9)
        for line in lines:
            self.assertTrue(line.strip(), f"blank output line: {line!r}")

    def test_payload_is_deterministic(self) -> None:
        ctx = make_context()
        self.assertEqual(build_letter_payload(ctx), build_letter_payload(ctx))

    def test_optional_sections_use_explicit_placeholders(self) -> None:
        rendered = render_advocacy_letter(
            make_context(statute_citations=(), summary_notes="")
        )
        self.assertIn("Statutory Citations: Unspecified", rendered)
        self.assertIn("Summary: None provided.", rendered)

    def test_error_messages_do_not_echo_input_values(self) -> None:
        with self.assertRaises(AdvocacyLetterError) as caught:
            make_context(billed_amount="Jane Doe SSN 123-45-6789")
        message = str(caught.exception)
        self.assertIn("billed_amount", message)
        self.assertNotIn("Jane Doe", message)
        self.assertNotIn("123-45-6789", message)

        with self.assertRaises(AdvocacyLetterError) as caught:
            make_context(statute_citations=("SSN 123-45-6789", "  "))
        self.assertNotIn("123-45-6789", str(caught.exception))

    def test_render_rejects_bad_context_and_redactor(self) -> None:
        with self.assertRaises(AdvocacyLetterError):
            render_advocacy_letter("not-a-context")  # type: ignore[arg-type]
        with self.assertRaises(AdvocacyLetterError):
            render_advocacy_letter(make_context(), redact=42)  # type: ignore[arg-type]
        with self.assertRaises(AdvocacyLetterError):
            render_advocacy_letter(make_context(), redact=lambda text: None)  # type: ignore[return-value]

    def test_payload_rejects_bad_sanitizer(self) -> None:
        with self.assertRaises(AdvocacyLetterError):
            build_letter_payload(make_context(), sanitizer=42)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
