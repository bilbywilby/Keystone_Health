"""Tests for Good Faith Estimate vs. final-bill PPDR evaluation."""

from __future__ import annotations

import unittest
from decimal import Decimal

from src.gfe_dispute import (
    GfeComparisonInput,
    LineItem,
    evaluate_gfe_dispute,
    evaluate_gfe_disputes,
    render_gfe_dispute_letter,
    to_cents,
)


def _payload(**overrides: object) -> GfeComparisonInput:
    values: dict[str, object] = {
        "patient_label": "self-pay-case",
        "provider_name": "Valley Outpatient Surgery",
        "provider_role": "convening_provider",
        "gfe_items": [LineItem("10060", "Procedure", Decimal("1200.00"))],
        "billed_items": [LineItem("10060", "Procedure", Decimal("1600.00"))],
    }
    values.update(overrides)
    return GfeComparisonInput(**values)  # type: ignore[arg-type]


class TestGfeDispute(unittest.TestCase):
    def test_exact_400_threshold_is_eligible(self) -> None:
        verdict = evaluate_gfe_dispute(_payload())
        self.assertTrue(verdict.meets_400_threshold)
        self.assertEqual(verdict.variance_amount, Decimal("400.00"))
        self.assertEqual(verdict.status, "PPDR_ELIGIBLE_OVER_400")

    def test_399_99_variance_is_below_threshold(self) -> None:
        payload = _payload(
            gfe_items=[LineItem("10060", "Procedure", "1200.00")],
            billed_items=[LineItem("10060", "Procedure", "1599.99")],
        )
        verdict = evaluate_gfe_dispute(payload)
        self.assertFalse(verdict.meets_400_threshold)
        self.assertEqual(verdict.variance_amount, Decimal("399.99"))
        self.assertEqual(verdict.status, "VARIANCE_UNDER_400_THRESHOLD")

    def test_unlisted_billed_items_and_letter_rendering(self) -> None:
        payload = _payload(
            provider_name="Keystone Imaging",
            provider_role="co_provider",
            gfe_items=[LineItem("74177", "CT Abdomen Pelvis", "600.00")],
            billed_items=[
                LineItem("74177", "CT Abdomen Pelvis", "650.00"),
                LineItem("99213", "Unscheduled Consult", "450.00"),
            ],
        )
        verdict = evaluate_gfe_dispute(payload)
        self.assertTrue(verdict.meets_400_threshold)
        self.assertEqual(verdict.variance_amount, Decimal("500.00"))
        self.assertEqual(len(verdict.unlisted_billed_items), 1)
        self.assertEqual(verdict.unlisted_billed_items[0].code, "99213")

        letter = render_gfe_dispute_letter(verdict)
        self.assertIn("PPDR_ELIGIBLE_OVER_400", letter)
        self.assertIn("[99213] Unscheduled Consult: $450.00", letter)
        self.assertIn("not legal advice", letter)

    def test_negative_variance_is_at_or_below_gfe(self) -> None:
        verdict = evaluate_gfe_dispute(
            _payload(billed_items=[LineItem("10060", "Procedure", "900.00")])
        )
        self.assertEqual(verdict.variance_amount, Decimal("-300.00"))
        self.assertEqual(verdict.status, "AT_OR_BELOW_GFE")

    def test_money_normalization_rejects_bool_and_non_finite(self) -> None:
        self.assertEqual(to_cents("$1,200.005"), Decimal("1200.01"))
        self.assertEqual(to_cents(7), Decimal("7.00"))
        for bad in (True, False, Decimal("NaN"), Decimal("Infinity")):
            with self.subTest(bad):
                with self.assertRaises((TypeError, ValueError)):
                    to_cents(bad)  # type: ignore[arg-type]
        for bad_str in ("", "   ", "N/A"):
            with self.subTest(bad_str):
                with self.assertRaises(ValueError):
                    to_cents(bad_str)

    def test_line_item_rounds_half_up_and_normalizes_code(self) -> None:
        item = LineItem(" 99213 ", "Visit", Decimal("10.005"))
        self.assertEqual(item.code, "99213")
        self.assertEqual(item.amount, Decimal("10.01"))

    def test_per_provider_totals_are_not_blended(self) -> None:
        first = _payload(provider_name="Provider A")
        second = _payload(
            provider_name="Provider B",
            billed_items=[LineItem("10060", "Procedure", Decimal("1300.00"))],
        )
        verdicts = evaluate_gfe_disputes([first, second])
        self.assertEqual(len(verdicts), 2)
        self.assertEqual(verdicts[0].provider_name, "Provider A")
        self.assertTrue(verdicts[0].meets_400_threshold)
        self.assertEqual(verdicts[1].provider_name, "Provider B")
        self.assertFalse(verdicts[1].meets_400_threshold)
        self.assertEqual(verdicts[1].variance_amount, Decimal("100.00"))

    def test_filing_deadline_from_bill_date_and_service_date_fallback(self) -> None:
        from_bill = evaluate_gfe_dispute(_payload(bill_date="2026-01-01"))
        self.assertEqual(from_bill.ppdr_deadline, "2026-05-01")

        from_service = evaluate_gfe_dispute(
            _payload(bill_date=None, service_date="2026-01-01")
        )
        self.assertEqual(from_service.ppdr_deadline, "2026-05-01")

        no_date = evaluate_gfe_dispute(_payload())
        self.assertIsNone(no_date.ppdr_deadline)

    def test_invalid_dates_and_window_are_rejected(self) -> None:
        for bad_date in ("01/01/2026", "2026-1-1", "not-a-date"):
            with self.subTest(bad_date):
                with self.assertRaises(ValueError):
                    evaluate_gfe_dispute(_payload(bill_date=bad_date))
        for bad_window in (0, -1, True, "120"):
            with self.subTest(bad_window):
                with self.assertRaises(ValueError):
                    _payload(ppdr_filing_window_days=bad_window)

    def test_letter_is_deterministic(self) -> None:
        verdict = evaluate_gfe_dispute(_payload(bill_date="2026-01-01"))
        self.assertEqual(
            render_gfe_dispute_letter(verdict),
            render_gfe_dispute_letter(verdict),
        )
        self.assertIn("Reference PPDR Deadline: 2026-05-01", render_gfe_dispute_letter(verdict))


if __name__ == "__main__":
    unittest.main()
