"""Unit tests for Pennsylvania 42 Pa.C.S. § 5525(a) SOL math and deadline matrix."""

from __future__ import annotations

import unittest
from datetime import date

from src.or_engine import (
    NoticeTemplateCode,
    _add_years_safe,
    calculate_response_deadline,
    evaluate_pa_sol,
)
from src.schema import RevivalEvent, SolProfile, TollingEvent


class SolMathTests(unittest.TestCase):
    def test_unexpired_within_four_years(self) -> None:
        sol = SolProfile(accrual_date=date(2023, 3, 15))
        res = evaluate_pa_sol(sol, date(2023, 3, 1), as_of_date=date(2026, 12, 11))
        self.assertEqual(res.sol_deadline, date(2027, 3, 15))
        self.assertFalse(res.expired)

    def test_expired_past_four_years(self) -> None:
        sol = SolProfile(accrual_date=date(2020, 2, 1))
        res = evaluate_pa_sol(sol, date(2020, 1, 15), as_of_date=date(2026, 12, 11))
        self.assertEqual(res.sol_deadline, date(2024, 2, 1))
        self.assertTrue(res.expired)

    def test_leap_day_accrual_handling(self) -> None:
        # 2024 is a leap year, so 2020-02-29 + 4 years = 2024-02-29
        sol = SolProfile(accrual_date=date(2020, 2, 29))
        res = evaluate_pa_sol(sol, date(2020, 2, 29), as_of_date=date(2024, 2, 29))
        self.assertEqual(res.sol_deadline, date(2024, 2, 29))
        self.assertFalse(res.expired)
        res_after = evaluate_pa_sol(sol, date(2020, 2, 29), as_of_date=date(2024, 3, 1))
        self.assertTrue(res_after.expired)
        # Non-leap target year clamps Feb 29 -> Feb 28
        self.assertEqual(_add_years_safe(date(2020, 2, 29), 3), date(2023, 2, 28))

    def test_tolling_extension_preserves_timeliness(self) -> None:
        sol = SolProfile(
            accrual_date=date(2022, 1, 10),
            tolling_events=(TollingEvent(date=date(2023, 5, 1), days=400, reason="stay"),),
        )
        res = evaluate_pa_sol(sol, date(2022, 1, 10), as_of_date=date(2026, 12, 11))
        self.assertEqual(res.tolling_days_applied, 400)
        self.assertEqual(res.sol_deadline, date(2027, 2, 14))
        self.assertFalse(res.expired)

    def test_tolling_extension_insufficient_still_expired(self) -> None:
        sol = SolProfile(
            accrual_date=date(2021, 1, 10),
            tolling_events=(TollingEvent(date=date(2022, 1, 10), days=30, reason="brief"),),
        )
        res = evaluate_pa_sol(sol, date(2021, 1, 10), as_of_date=date(2026, 12, 11))
        self.assertEqual(res.sol_deadline, date(2025, 2, 9))
        self.assertTrue(res.expired)

    def test_revival_event_resets_four_year_clock(self) -> None:
        sol = SolProfile(
            accrual_date=date(2019, 1, 1),
            tolling_events=(TollingEvent(date=date(2020, 6, 1), days=90, reason="prior"),),
            revival_events=(RevivalEvent(date=date(2024, 6, 1), reason="written_ack"),),
        )
        res = evaluate_pa_sol(sol, date(2019, 1, 1), as_of_date=date(2026, 12, 11))
        self.assertTrue(res.revived)
        self.assertEqual(res.effective_start_date, date(2024, 6, 1))
        self.assertEqual(res.tolling_days_applied, 0)
        self.assertEqual(res.sol_deadline, date(2028, 6, 1))
        self.assertFalse(res.expired)

    def test_statutory_deadline_matrix(self) -> None:
        base = date(2026, 12, 1)
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_A1, base),
            date(2026, 12, 31),
        )
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_A2, base),
            date(2026, 12, 31),
        )
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_B, base),
            date(2026, 12, 15),
        )
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_C, base),
            date(2026, 12, 31),
        )
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_D, base),
            date(2027, 3, 31),
        )


if __name__ == "__main__":
    unittest.main()
