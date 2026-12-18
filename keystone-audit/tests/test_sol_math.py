"""Statute-of-limitations date math and PA SOL rule tests."""

from __future__ import annotations

import datetime as dt
import unittest

from audit_engine import (
    AuditConfig,
    AuditEngine,
    Severity,
    SolAccrualBasis,
    add_years,
    rule_statute_of_limitations,
)
from schema import ClaimRecord, DebtSnapshot, SourceType

AS_OF = dt.date(2026, 12, 14)


def make_record(**debt_fields) -> ClaimRecord:
    return ClaimRecord(
        record_id="R-SOL-1",
        source_type=SourceType.COLLECTION_LETTER,
        debt=DebtSnapshot(**debt_fields),
    )


def config(**kwargs) -> AuditConfig:
    kwargs.setdefault("as_of", AS_OF)
    return AuditConfig(**kwargs)


class AddYearsTests(unittest.TestCase):
    def test_regular_date(self):
        self.assertEqual(
            add_years(dt.date(2020, 1, 15), 4), dt.date(2024, 1, 15)
        )

    def test_leap_day_clamps_to_feb_28(self):
        self.assertEqual(
            add_years(dt.date(2024, 2, 29), 1), dt.date(2025, 2, 28)
        )

    def test_leap_day_into_leap_year(self):
        self.assertEqual(
            add_years(dt.date(2024, 2, 29), 2), dt.date(2026, 2, 28)
        )
        self.assertEqual(
            add_years(dt.date(2020, 2, 29), 4), dt.date(2024, 2, 29)
        )

    def test_zero_years(self):
        value = dt.date(2024, 2, 29)
        self.assertEqual(add_years(value, 0), value)

    def test_negative_years_rejected(self):
        with self.assertRaises(ValueError):
            add_years(dt.date(2024, 1, 1), -1)


class StatuteOfLimitationsTests(unittest.TestCase):
    def test_expired_claim(self):
        record = make_record(date_of_service=dt.date(2020, 1, 15))
        [finding] = rule_statute_of_limitations(record, config())
        self.assertEqual(finding.code, "SOL-EXPIRED")
        self.assertEqual(finding.severity, Severity.HIGH)
        self.assertEqual(finding.facts["expiration_date"], "2024-01-15")
        self.assertEqual(
            finding.facts["days_past_expiration"],
            str((AS_OF - dt.date(2024, 1, 15)).days),
        )

    def test_active_claim(self):
        record = make_record(date_of_service=dt.date(2023, 12, 14))
        [finding] = rule_statute_of_limitations(record, config())
        self.assertEqual(finding.code, "SOL-ACTIVE")
        self.assertEqual(finding.severity, Severity.INFO)
        self.assertEqual(finding.facts["expiration_date"], "2027-12-14")
        self.assertEqual(finding.facts["days_remaining"], "365")

    def test_anniversary_is_flagged(self):
        # Conservative: the exact anniversary is treated as expired.
        record = make_record(date_of_service=dt.date(2020, 1, 15))
        [finding] = rule_statute_of_limitations(
            record, config(as_of=dt.date(2024, 1, 15))
        )
        self.assertEqual(finding.code, "SOL-EXPIRED")

    def test_last_payment_restarts_period(self):
        record = make_record(
            date_of_service=dt.date(2019, 1, 1),
            last_payment_date=dt.date(2023, 1, 1),
        )
        [finding] = rule_statute_of_limitations(record, config())
        self.assertEqual(finding.code, "SOL-ACTIVE")
        self.assertEqual(finding.facts["restarted_by_payment"], "2023-01-01")
        self.assertEqual(finding.facts["expiration_date"], "2027-01-01")

    def test_restart_can_be_disabled(self):
        record = make_record(
            date_of_service=dt.date(2019, 1, 1),
            last_payment_date=dt.date(2023, 1, 1),
        )
        [finding] = rule_statute_of_limitations(
            record, config(sol_restart_on_payment=False)
        )
        self.assertEqual(finding.code, "SOL-EXPIRED")

    def test_payment_before_accrual_does_not_restart(self):
        record = make_record(
            date_of_service=dt.date(2020, 1, 1),
            last_payment_date=dt.date(2019, 1, 1),
        )
        [finding] = rule_statute_of_limitations(record, config())
        self.assertEqual(finding.code, "SOL-EXPIRED")
        self.assertNotIn("restarted_by_payment", finding.facts)

    def test_missing_accrual_date_reports_gap(self):
        record = make_record()
        [finding] = rule_statute_of_limitations(record, config())
        self.assertEqual(finding.code, "SOL-DATA")
        self.assertIn("date_of_service date", finding.gaps)

    def test_missing_debt_section_reports_gap(self):
        record = ClaimRecord(
            record_id="R-SOL-2", source_type=SourceType.EOB
        )
        [finding] = rule_statute_of_limitations(record, config())
        self.assertEqual(finding.code, "SOL-DATA")
        self.assertTrue(finding.gaps)

    def test_first_delinquency_basis(self):
        record = make_record(
            date_of_service=dt.date(2010, 1, 1),
            date_first_delinquency=dt.date(2023, 6, 1),
        )
        [finding] = rule_statute_of_limitations(
            record,
            config(sol_accrual_basis=SolAccrualBasis.FIRST_DELINQUENCY),
        )
        self.assertEqual(finding.code, "SOL-ACTIVE")
        self.assertEqual(finding.facts["accrual_basis"], "first_delinquency")

    def test_engine_runs_sol_rule(self):
        record = make_record(date_of_service=dt.date(2020, 1, 15))
        report = AuditEngine(config()).audit(record)
        codes = [finding.code for finding in report.findings]
        self.assertIn("SOL-EXPIRED", codes)


if __name__ == "__main__":
    unittest.main()
