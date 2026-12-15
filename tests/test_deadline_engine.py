"""Tests for the pure deadline/SOL engine."""

from __future__ import annotations

import datetime as dt
import unittest
from pathlib import Path

from src.deadline_engine import (
    DeadlineRule,
    DeadlineRuleError,
    add_months_clamped,
    add_years_clamped,
    compute_deadline,
    days_remaining,
    is_expired,
    load_rules_json,
    rule_from_dict,
)


class TestDateMath(unittest.TestCase):
    def test_add_years_clamped_leap_day(self) -> None:
        # 2024-02-29 + 4 years -> 2028-02-29 (leap) is fine
        self.assertEqual(add_years_clamped(dt.date(2024, 2, 29), 4), dt.date(2028, 2, 29))
        # 2023-02-28 + 1 year -> 2024-02-28 (no drift)
        self.assertEqual(add_years_clamped(dt.date(2023, 2, 28), 1), dt.date(2024, 2, 28))
        # 2024-02-29 + 1 year -> 2025-02-28 (clamped)
        self.assertEqual(add_years_clamped(dt.date(2024, 2, 29), 1), dt.date(2025, 2, 28))

    def test_add_months_clamped_end_of_month(self) -> None:
        self.assertEqual(add_months_clamped(dt.date(2026, 1, 31), 1), dt.date(2026, 2, 28))
        self.assertEqual(add_months_clamped(dt.date(2024, 1, 31), 1), dt.date(2024, 2, 29))


class TestDeadlineRule(unittest.TestCase):
    def test_requires_exactly_one_duration(self) -> None:
        with self.assertRaises(DeadlineRuleError):
            DeadlineRule(name="x", citation="c", trigger="t", days=1, years=1)
        with self.assertRaises(DeadlineRuleError):
            DeadlineRule(name="x", citation="c", trigger="t")

    def test_unknown_rule_field_fails_loudly(self) -> None:
        with self.assertRaises(DeadlineRuleError):
            rule_from_dict("bad", {"citation": "c", "trigger": "t", "days": 1, "window": 30})


class TestComputeDeadline(unittest.TestCase):
    def test_pa_sol_4y_known_answer(self) -> None:
        rule = DeadlineRule(
            name="pa_contract_sol_4y",
            citation="42 Pa.C.S. § 5525(a)",
            trigger="service_date",
            years=4,
        )
        comp = compute_deadline(rule, dt.date(2022, 3, 15), as_of=dt.date(2026, 3, 15))
        self.assertEqual(comp.end_date, dt.date(2026, 3, 15))
        self.assertEqual(comp.days_remaining, 0)
        self.assertFalse(comp.expired)  # inclusive end: end date is allowed

    def test_pa_sol_expired_after_end(self) -> None:
        rule = DeadlineRule(name="pa_sol", citation="42 Pa.C.S. § 5525(a)", trigger="service_date", years=4)
        comp = compute_deadline(rule, dt.date(2022, 3, 15), as_of=dt.date(2026, 3, 16))
        self.assertTrue(comp.expired)
        self.assertEqual(comp.days_remaining, -1)

    def test_30_day_window(self) -> None:
        rule = DeadlineRule(name="fdcpa_30d", citation="15 U.S.C. § 1692g(b)", trigger="notice_receipt", days=30)
        comp = compute_deadline(rule, dt.date(2026, 1, 1), as_of=dt.date(2026, 1, 15))
        self.assertEqual(comp.end_date, dt.date(2026, 1, 31))
        self.assertEqual(comp.days_remaining, 16)
        self.assertFalse(comp.expired)

    def test_non_inclusive_end(self) -> None:
        rule = DeadlineRule(name="x", citation="c", trigger="t", days=10, inclusive_end=False)
        comp = compute_deadline(rule, dt.date(2026, 1, 1), as_of=dt.date(2026, 1, 11))
        self.assertEqual(comp.days_remaining, 0)
        self.assertTrue(comp.expired)  # non-inclusive: end day is not allowed

    def test_requires_date_types(self) -> None:
        rule = DeadlineRule(name="x", citation="c", trigger="t", days=1)
        with self.assertRaises(DeadlineRuleError):
            compute_deadline(rule, "2026-01-01", as_of=dt.date(2026, 1, 2))  # type: ignore[arg-type]
        with self.assertRaises(DeadlineRuleError):
            compute_deadline(rule, dt.date(2026, 1, 1), as_of="2026-01-02")  # type: ignore[arg-type]

    def test_helper_functions(self) -> None:
        rule = DeadlineRule(name="x", citation="c", trigger="t", days=10)
        self.assertEqual(days_remaining(rule, dt.date(2026, 1, 1), as_of=dt.date(2026, 1, 5)), 6)
        self.assertFalse(is_expired(rule, dt.date(2026, 1, 1), as_of=dt.date(2026, 1, 5)))


class TestLoadRules(unittest.TestCase):
    def test_load_reference_rules_json(self) -> None:
        path = Path(__file__).resolve().parents[1] / "references" / "deadline_rules.json"
        rules = load_rules_json(path)
        self.assertIn("pa_contract_sol_4y", rules)
        self.assertIn("ppdr_gfe_filing_window_120d", rules)
        self.assertEqual(rules["pa_contract_sol_4y"].years, 4)
        self.assertEqual(rules["ppdr_gfe_filing_window_120d"].days, 120)

    def test_load_rejects_bad_shape(self) -> None:
        import tempfile, json, os
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text(json.dumps({"nope": {}}))
            with self.assertRaises(DeadlineRuleError):
                load_rules_json(p)
