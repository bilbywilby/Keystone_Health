"""Unit tests for the statutory and pricing audit engine."""

from __future__ import annotations

import datetime as dt
import unittest
from decimal import Decimal

from src.audit_engine import (
    AuditEngine,
    AuditViolation,
    ClaimRecord,
    ClaimStatus,
    CollectorType,
    MPFSHeuristicRule,
    NetworkStatus,
    NonProfit501rRule,
    NSACostSharingRule,
    PASOLRule,
    add_years_clamped,
    calculate_fmv,
    get_pa_py2027_multiplier,
    money,
)
from src.mpfs_fmv import (
    MPFSItem,
    PARatingAreaRegistry,
    calculate_fmv as calculate_mpfs_fmv,
)


def _make_record(**overrides: object) -> ClaimRecord:
    base: dict[str, object] = {
        "claim_id": "CLM-2026-0001",
        "service_date": dt.date(2025, 3, 1),
        "audit_date": dt.date(2026, 12, 13),
        "billed_amount": Decimal("101.20"),
        "paid_amount": Decimal("80.96"),
        "patient_responsibility": Decimal("20.24"),
        "mpfs_base_rate": Decimal("100.00"),
        "rating_area": "RA3",
        "modifier": Decimal("1.0"),
        "network_status": NetworkStatus.IN_NETWORK,
        "is_emergency_service": False,
        "at_in_network_facility": False,
        "is_nonprofit_hospital": False,
        "eca_initiated": False,
        "fap_determination_complete": True,
        "collector_type": CollectorType.NONE,
    }
    base.update(overrides)
    return ClaimRecord(**base)  # type: ignore[arg-type]


class TestDateAndPricingHelpers(unittest.TestCase):
    def test_money_rounds_half_up_to_two_decimal_places(self) -> None:
        self.assertEqual(money(Decimal("12.345")), Decimal("12.35"))
        self.assertEqual(money("12.344"), Decimal("12.34"))
        self.assertEqual(money(100), Decimal("100.00"))

    def test_add_years_clamped_leap_day_and_non_leap_years(self) -> None:
        # 2024 is a leap year; 2024 + 4 = 2028 is also a leap year -> Feb 29 preserved.
        self.assertEqual(
            add_years_clamped(dt.date(2024, 2, 29), 4),
            dt.date(2028, 2, 29),
        )
        # 2023 + 4 = 2027 (common year); if started Feb 28 in 2025 -> Feb 28 in 2029.
        self.assertEqual(
            add_years_clamped(dt.date(2025, 2, 28), 4),
            dt.date(2029, 2, 28),
        )
        # Clamping a Feb 29 input into a non-leap target year (e.g., +1 year to 2025 -> Feb 28).
        self.assertEqual(
            add_years_clamped(dt.date(2024, 2, 29), 1),
            dt.date(2025, 2, 28),
        )

    def test_pa_py2027_rating_areas_and_invalid_code(self) -> None:
        self.assertEqual(get_pa_py2027_multiplier("ra1"), Decimal("1.042"))
        self.assertEqual(get_pa_py2027_multiplier(" RA9 "), Decimal("1.005"))
        with self.assertRaises(ValueError):
            get_pa_py2027_multiplier("RA0")

    def test_calculate_fmv_applies_gpci_and_modifier(self) -> None:
        fmv = calculate_fmv(Decimal("200.00"), Decimal("1.012"), Decimal("1.25"))
        self.assertEqual(fmv, Decimal("253.00"))


class TestPASOLRule(unittest.TestCase):
    def setUp(self) -> None:
        self.rule = PASOLRule()
        self.fmv = Decimal("100.00")

    def test_exact_four_year_boundary_passes(self) -> None:
        record = _make_record(
            service_date=dt.date(2022, 12, 13),
            audit_date=dt.date(2026, 12, 13),
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))

    def test_one_day_past_four_years_triggers_violation(self) -> None:
        record = _make_record(
            service_date=dt.date(2022, 12, 12),
            audit_date=dt.date(2026, 12, 13),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsInstance(violation, AuditViolation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "PA_SOL_4YR")
        self.assertEqual(violation.citation, "42 Pa.C.S. § 5525(a)")
        self.assertEqual(violation.severity, "HIGH")

    def test_leap_day_service_date_clamped_deadline(self) -> None:
        # 2020-02-29 + 4 years -> 2024-02-29 (leap year).
        on_deadline = _make_record(
            service_date=dt.date(2020, 2, 29),
            audit_date=dt.date(2024, 2, 29),
        )
        after_deadline = _make_record(
            service_date=dt.date(2020, 2, 29),
            audit_date=dt.date(2024, 3, 1),
        )
        self.assertIsNone(self.rule.evaluate(on_deadline, self.fmv))
        violation = self.rule.evaluate(after_deadline, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "PA_SOL_4YR")


class TestNSACostSharingRule(unittest.TestCase):
    def setUp(self) -> None:
        self.rule = NSACostSharingRule()
        self.fmv = Decimal("200.00")

    def test_in_network_claim_never_flagged(self) -> None:
        record = _make_record(
            network_status=NetworkStatus.IN_NETWORK,
            is_emergency_service=True,
            at_in_network_facility=True,
            billed_amount=Decimal("500.00"),
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))

    def test_out_of_network_emergency_above_fmv_flagged(self) -> None:
        record = _make_record(
            network_status=NetworkStatus.OUT_OF_NETWORK,
            is_emergency_service=True,
            at_in_network_facility=False,
            billed_amount=Decimal("200.01"),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "NSA_SURPRISE_BILL")
        self.assertEqual(violation.severity, "CRITICAL")

    def test_out_of_network_in_network_facility_above_fmv_flagged(self) -> None:
        record = _make_record(
            network_status=NetworkStatus.OUT_OF_NETWORK,
            is_emergency_service=False,
            at_in_network_facility=True,
            billed_amount=Decimal("250.00"),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "NSA_SURPRISE_BILL")

    def test_out_of_network_at_or_below_fmv_not_flagged(self) -> None:
        record = _make_record(
            network_status=NetworkStatus.OUT_OF_NETWORK,
            is_emergency_service=True,
            at_in_network_facility=True,
            billed_amount=Decimal("200.00"),
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))


class TestNonProfit501rRule(unittest.TestCase):
    def setUp(self) -> None:
        self.rule = NonProfit501rRule()
        self.fmv = Decimal("150.00")

    def test_eca_before_fap_determination_on_nonprofit_flagged(self) -> None:
        record = _make_record(
            is_nonprofit_hospital=True,
            eca_initiated=True,
            fap_determination_complete=False,
            collector_type=CollectorType.THIRD_PARTY,
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.rule_id, "IRC_501R_ECA")
        self.assertEqual(violation.citation, "26 U.S.C. § 501(r)(6)")
        self.assertEqual(violation.severity, "CRITICAL")

    def test_eca_after_fap_determination_not_flagged(self) -> None:
        record = _make_record(
            is_nonprofit_hospital=True,
            eca_initiated=True,
            fap_determination_complete=True,
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))

    def test_for_profit_or_non_eca_not_flagged(self) -> None:
        record = _make_record(
            is_nonprofit_hospital=False,
            eca_initiated=True,
            fap_determination_complete=False,
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))


class TestMPFSHeuristicRuleAndAuditEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.rule = MPFSHeuristicRule()
        self.engine = AuditEngine()
        # RA3 multiplier = 1.012; with mpfs_base_rate = 100.00 and modifier = 1.0 -> FMV = 101.20.
        self.fmv = Decimal("101.20")

    def test_below_fifteen_percent_variance_passes(self) -> None:
        record = _make_record(
            mpfs_base_rate=Decimal("100.00"),
            rating_area="RA3",
            billed_amount=Decimal("115.00"),  # ratio 1.1364 -> +13.64%
        )
        self.assertIsNone(self.rule.evaluate(record, self.fmv))
        result = self.engine.audit(record)
        self.assertEqual(result.fmv_amount, Decimal("101.20"))
        self.assertEqual(result.variance_ratio, Decimal("1.1364"))
        self.assertEqual(result.variance_pct, Decimal("13.64"))
        self.assertEqual(result.status, ClaimStatus.PASS)
        self.assertEqual(result.violations, [])

    def test_exact_fifteen_percent_variance_is_potential_audit(self) -> None:
        # Exact +15.00% over FMV 101.20 -> 101.20 * 1.15 = 116.38
        record = _make_record(
            mpfs_base_rate=Decimal("100.00"),
            rating_area="RA3",
            billed_amount=Decimal("116.38"),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.severity, "MEDIUM")

        result = self.engine.audit(record)
        self.assertEqual(result.variance_pct, Decimal("15.00"))
        self.assertEqual(result.status, ClaimStatus.POTENTIAL_AUDIT)

    def test_exact_forty_percent_variance_remains_potential_audit(self) -> None:
        # Exact +40.00% over FMV 101.20 -> 101.20 * 1.40 = 141.68
        record = _make_record(
            mpfs_base_rate=Decimal("100.00"),
            rating_area="RA3",
            billed_amount=Decimal("141.68"),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.severity, "MEDIUM")

        result = self.engine.audit(record)
        self.assertEqual(result.variance_pct, Decimal("40.00"))
        self.assertEqual(result.status, ClaimStatus.POTENTIAL_AUDIT)

    def test_above_forty_percent_variance_is_critical_overcharge(self) -> None:
        # 101.20 * 1.4001 = 141.69012 -> billed 141.69 -> ratio 1.4001 -> +40.01%
        record = _make_record(
            mpfs_base_rate=Decimal("100.00"),
            rating_area="RA3",
            billed_amount=Decimal("141.69"),
        )
        violation = self.rule.evaluate(record, self.fmv)
        self.assertIsNotNone(violation)
        assert violation is not None
        self.assertEqual(violation.severity, "HIGH")

        result = self.engine.audit(record)
        self.assertEqual(result.variance_pct, Decimal("40.01"))
        self.assertEqual(result.status, ClaimStatus.CRITICAL_OVERCHARGE)

    def test_three_x_ratio_triggers_critical_overcharge(self) -> None:
        record = _make_record(
            mpfs_base_rate=Decimal("100.00"),
            rating_area="RA3",
            billed_amount=Decimal("303.60"),  # exact 3.0000x FMV 101.20
        )
        result = self.engine.audit(record)
        self.assertEqual(result.variance_ratio, Decimal("3.0000"))
        self.assertEqual(result.status, ClaimStatus.CRITICAL_OVERCHARGE)

    def test_statutory_violation_sets_flagged_status_and_collects_all_rules(self) -> None:
        record = _make_record(
            claim_id="CLM-MULTI-009",
            service_date=dt.date(2020, 1, 1),
            audit_date=dt.date(2026, 12, 13),
            mpfs_base_rate=Decimal("100.00"),
            rating_area="RA3",
            billed_amount=Decimal("350.00"),
            network_status=NetworkStatus.OUT_OF_NETWORK,
            is_emergency_service=True,
            is_nonprofit_hospital=True,
            eca_initiated=True,
            fap_determination_complete=False,
        )
        result = self.engine.audit(record)
        self.assertEqual(result.status, ClaimStatus.FLAGGED)
        rule_ids = [v.rule_id for v in result.violations]
        self.assertEqual(
            rule_ids,
            [
                "PA_SOL_4YR",
                "NSA_SURPRISE_BILL",
                "IRC_501R_ECA",
                "MPFS_FMV_VARIANCE",
            ],
        )


class UnifiedGPCITests(unittest.TestCase):
    """The RVU path shares the work/PE/MP GPCI triple with src.mpfs_fmv.py."""

    def _rvu_record(self, **overrides: object) -> ClaimRecord:
        values: dict[str, object] = {
            "claim_id": "CLM-GPCI-001",
            "service_date": dt.date(2026, 1, 1),
            "audit_date": dt.date(2026, 6, 1),
            "billed_amount": Decimal("120.00"),
            "paid_amount": Decimal("80.00"),
            "patient_responsibility": Decimal("20.00"),
            "mpfs_base_rate": Decimal("100.00"),
            "rating_area": "RA3",
            "work_rvu": Decimal("1.92"),
            "pe_rvu_non_facility": Decimal("1.30"),
            "pe_rvu_facility": Decimal("0.76"),
            "mp_rvu": Decimal("0.15"),
            "conversion_factor": Decimal("30.00"),
        }
        values.update(overrides)
        return _make_record(**values)

    def _expected(self, rating_area: str, facility: bool = False) -> Decimal:
        item = MPFSItem(
            hcpcs_code="CLM-GPCI-001",
            work_rvu=Decimal("1.92"),
            non_facility_pe_rvu=Decimal("1.30"),
            facility_pe_rvu=Decimal("0.76"),
            mp_rvu=Decimal("0.15"),
        )
        return calculate_mpfs_fmv(
            item,
            PARatingAreaRegistry().get_multiplier(rating_area),
            is_facility=facility,
            conversion_factor=Decimal("30.00"),
            fmv_multiplier=Decimal("1.0"),
        ).fair_market_value

    def test_rvu_path_matches_mpfs_calculator(self) -> None:
        result = AuditEngine().audit(self._rvu_record())
        self.assertEqual(result.rating_area, "RA3")
        self.assertEqual(result.fmv_amount, self._expected("RA3"))
        self.assertEqual(result.fmv_amount, Decimal("97.13"))

    def test_facility_uses_facility_pe(self) -> None:
        engine = AuditEngine()
        non_facility = engine.audit(self._rvu_record(is_facility=False))
        facility = engine.audit(self._rvu_record(is_facility=True))
        self.assertLess(facility.fmv_amount, non_facility.fmv_amount)
        self.assertEqual(facility.fmv_amount, self._expected("RA3", facility=True))

    def test_county_resolves_to_rating_area(self) -> None:
        result = AuditEngine().audit(
            self._rvu_record(county="Lehigh County, PA", rating_area="RA3")
        )
        self.assertEqual(result.rating_area, "RA6")
        self.assertEqual(result.fmv_amount, self._expected("RA6"))

    def test_zero_rvu_components_are_valid(self) -> None:
        result = AuditEngine().audit(
            self._rvu_record(
                work_rvu=Decimal("0"),
                pe_rvu_non_facility=Decimal("0"),
                pe_rvu_facility=Decimal("0"),
                mp_rvu=Decimal("0"),
            )
        )
        self.assertEqual(result.fmv_amount, Decimal("0.00"))
        self.assertEqual(result.status, ClaimStatus.PASS)

    def test_legacy_base_rate_path_is_unchanged(self) -> None:
        result = AuditEngine().audit(_make_record())
        self.assertEqual(result.rating_area, "RA3")
        self.assertEqual(result.fmv_amount, Decimal("101.20"))


if __name__ == "__main__":
    unittest.main()
