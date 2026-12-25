"""Tests for the statutory audit rules beyond the SOL math."""

from __future__ import annotations

import datetime as dt
import json
import unittest
from decimal import Decimal

from audit_engine import (
    AuditConfig,
    AuditEngine,
    FeeSchedule,
    Severity,
    rule_501r_eca,
    rule_collection_track,
    rule_mpfs_pricing,
    rule_no_surprises_act,
    rule_validation_notice,
)
from schema import (
    ClaimRecord,
    DebtSnapshot,
    EcaType,
    FacilityType,
    NetworkStatus,
    PiiSanitizer,
    Provider,
    ServiceLine,
    SourceType,
)

AS_OF = dt.date(2026, 12, 14)


def make_config(**kwargs) -> AuditConfig:
    kwargs.setdefault("as_of", AS_OF)
    return AuditConfig(**kwargs)


def make_record(**kwargs) -> ClaimRecord:
    fields = {"record_id": "R-1", "source_type": SourceType.COLLECTION_LETTER}
    fields.update(kwargs)
    return ClaimRecord(**fields)


def oon_provider(**kwargs) -> Provider:
    fields = {
        "name": "Keystone Hospital",
        "emergency_services": True,
        "network_status": NetworkStatus.OUT_OF_NETWORK,
    }
    fields.update(kwargs)
    return Provider(**fields)


def nonprofit_provider(**kwargs) -> Provider:
    fields = {"name": "Keystone Hospital", "nonprofit_hospital": True}
    fields.update(kwargs)
    return Provider(**fields)


class CollectionTrackTests(unittest.TestCase):
    def test_third_party_agency_selects_fdcpa(self):
        record = make_record(debt=DebtSnapshot(collection_agency="Agency"))
        [finding] = rule_collection_track(record, make_config())
        self.assertEqual(finding.code, "COLL-TRACK-FDCPA")

    def test_original_creditor_selects_fceua(self):
        [finding] = rule_collection_track(make_record(), make_config())
        self.assertEqual(finding.code, "COLL-TRACK-FCEUA")

    def test_collection_agency_provider_selects_fdcpa(self):
        record = make_record(
            provider=Provider(
                name="Agency", facility_type=FacilityType.COLLECTION_AGENCY
            )
        )
        [finding] = rule_collection_track(record, make_config())
        self.assertEqual(finding.code, "COLL-TRACK-FDCPA")


class ValidationNoticeTests(unittest.TestCase):
    def test_missing_notice(self):
        record = make_record(
            debt=DebtSnapshot(
                collection_agency="Agency",
                statement_date=dt.date(2024, 1, 1),
            )
        )
        [finding] = rule_validation_notice(record, make_config())
        self.assertEqual(finding.code, "COLL-NO-VALIDATION")
        self.assertEqual(finding.severity, Severity.MEDIUM)

    def test_timely_notice(self):
        record = make_record(
            debt=DebtSnapshot(
                collection_agency="Agency",
                initial_communication_date=dt.date(2024, 1, 1),
                validation_notice_sent=dt.date(2024, 1, 5),
            )
        )
        [finding] = rule_validation_notice(record, make_config())
        self.assertEqual(finding.code, "COLL-VALIDATION-TIMELY")
        self.assertEqual(finding.facts["deadline_date"], "2024-01-06")

    def test_late_notice(self):
        record = make_record(
            debt=DebtSnapshot(
                collection_agency="Agency",
                initial_communication_date=dt.date(2024, 1, 1),
                validation_notice_sent=dt.date(2024, 1, 10),
            )
        )
        [finding] = rule_validation_notice(record, make_config())
        self.assertEqual(finding.code, "COLL-VALIDATION-LATE")
        self.assertEqual(finding.severity, Severity.MEDIUM)

    def test_unknown_initial_communication_date(self):
        record = make_record(
            debt=DebtSnapshot(
                collection_agency="Agency",
                validation_notice_sent=dt.date(2024, 1, 5),
            )
        )
        [finding] = rule_validation_notice(record, make_config())
        self.assertEqual(finding.code, "COLL-VALIDATION-UNVERIFIED")

    def test_ignored_without_collection_activity(self):
        record = make_record(
            source_type=SourceType.EOB,
            debt=DebtSnapshot(principal_cents=1000),
        )
        self.assertEqual(rule_validation_notice(record, make_config()), [])


class NoSurprisesActTests(unittest.TestCase):
    def test_not_applicable_without_emergency_services(self):
        record = make_record(
            provider=Provider(
                name="Clinic", network_status=NetworkStatus.OUT_OF_NETWORK
            )
        )
        self.assertEqual(rule_no_surprises_act(record, make_config()), [])

    def test_in_network_emergency_has_no_nsa_finding(self):
        record = make_record(
            provider=Provider(
                name="Hospital",
                emergency_services=True,
                network_status=NetworkStatus.IN_NETWORK,
            )
        )
        self.assertEqual(rule_no_surprises_act(record, make_config()), [])

    def test_unknown_network_status_reports_gap(self):
        record = make_record(
            provider=Provider(name="Hospital", emergency_services=True)
        )
        [finding] = rule_no_surprises_act(record, make_config())
        self.assertEqual(finding.code, "NSA-NETWORK-UNKNOWN")

    def test_balance_billing(self):
        record = make_record(
            provider=oon_provider(),
            service_lines=(
                ServiceLine(
                    cpt="99284",
                    allowed_cents=100000,
                    patient_resp_cents=150000,
                ),
            ),
        )
        findings = rule_no_surprises_act(record, make_config())
        codes = [finding.code for finding in findings]
        self.assertIn("NSA-APPLIES", codes)
        self.assertIn("NSA-BALANCE-BILLING", codes)
        balance = next(
            finding
            for finding in findings
            if finding.code == "NSA-BALANCE-BILLING"
        )
        self.assertEqual(balance.severity, Severity.HIGH)
        self.assertEqual(balance.facts["total_allowed_cents"], "100000")

    def test_cost_sharing_ceiling_exceeded(self):
        record = make_record(
            provider=oon_provider(),
            service_lines=(
                ServiceLine(
                    cpt="99284",
                    allowed_cents=100000,
                    patient_resp_cents=30000,
                ),
            ),
        )
        findings = rule_no_surprises_act(
            record, make_config(nsa_cost_share_ceiling=Decimal("0.2"))
        )
        codes = [finding.code for finding in findings]
        self.assertIn("NSA-COST-SHARING", codes)

    def test_cost_sharing_within_ceiling(self):
        record = make_record(
            provider=oon_provider(),
            service_lines=(
                ServiceLine(
                    cpt="99284",
                    allowed_cents=100000,
                    patient_resp_cents=15000,
                ),
            ),
        )
        findings = rule_no_surprises_act(
            record, make_config(nsa_cost_share_ceiling=Decimal("0.2"))
        )
        codes = [finding.code for finding in findings]
        self.assertIn("NSA-COST-SHARING-OK", codes)

    def test_missing_allowed_amount_reports_gap(self):
        record = make_record(
            provider=oon_provider(),
            service_lines=(
                ServiceLine(cpt="99284", patient_resp_cents=1000),
            ),
        )
        findings = rule_no_surprises_act(record, make_config())
        codes = [finding.code for finding in findings]
        self.assertIn("NSA-DATA", codes)

    def test_missing_service_lines_reports_gap(self):
        record = make_record(provider=oon_provider())
        findings = rule_no_surprises_act(record, make_config())
        codes = [finding.code for finding in findings]
        self.assertIn("NSA-DATA", codes)


class NonprofitHospitalTests(unittest.TestCase):
    def test_not_applicable_for_for_profit_provider(self):
        record = make_record(provider=Provider(name="Hospital"))
        self.assertEqual(rule_501r_eca(record, make_config()), [])

    def test_missing_debt_reports_gap(self):
        record = make_record(provider=nonprofit_provider())
        [finding] = rule_501r_eca(record, make_config())
        self.assertEqual(finding.code, "501R-DATA")

    def test_premature_eca(self):
        record = make_record(
            provider=nonprofit_provider(),
            debt=DebtSnapshot(
                statement_date=dt.date(2024, 1, 1),
                eca_date=dt.date(2024, 5, 1),
                eca_type=EcaType.CREDIT_REPORTING,
            ),
        )
        findings = rule_501r_eca(record, make_config())
        codes = [finding.code for finding in findings]
        self.assertIn("501R-ECA-PREMATURE", codes)
        premature = next(
            finding
            for finding in findings
            if finding.code == "501R-ECA-PREMATURE"
        )
        self.assertEqual(premature.facts["earliest_eca_date"], "2024-08-28")

    def test_eca_after_wait(self):
        record = make_record(
            provider=nonprofit_provider(),
            debt=DebtSnapshot(
                statement_date=dt.date(2024, 1, 1),
                eca_date=dt.date(2024, 10, 1),
            ),
        )
        findings = rule_501r_eca(record, make_config())
        codes = [finding.code for finding in findings]
        self.assertIn("501R-ECA-TIMING-OK", codes)

    def test_financial_assistance_moratorium(self):
        record = make_record(
            provider=nonprofit_provider(),
            debt=DebtSnapshot(
                collection_agency="Agency",
                financial_assistance_pending=True,
            ),
        )
        findings = rule_501r_eca(record, make_config())
        codes = [finding.code for finding in findings]
        self.assertIn("501R-FAP-MORATORIUM", codes)

    def test_eca_after_financial_assistance_application(self):
        record = make_record(
            provider=nonprofit_provider(),
            debt=DebtSnapshot(
                statement_date=dt.date(2023, 1, 1),
                eca_date=dt.date(2024, 5, 1),
                financial_assistance_application_date=dt.date(2024, 4, 1),
            ),
        )
        findings = rule_501r_eca(record, make_config())
        codes = [finding.code for finding in findings]
        self.assertIn("501R-ECA-AFTER-FAP", codes)

    def test_collection_without_eca_date(self):
        record = make_record(
            provider=nonprofit_provider(),
            debt=DebtSnapshot(collection_agency="Agency"),
        )
        findings = rule_501r_eca(record, make_config())
        codes = [finding.code for finding in findings]
        self.assertIn("501R-ECA-UNVERIFIED", codes)


class PricingTests(unittest.TestCase):
    def setUp(self):
        self.schedule = FeeSchedule.from_mapping(
            {"99284": 10000, "99285": 20000}
        )

    def test_no_service_lines(self):
        self.assertEqual(
            rule_mpfs_pricing(make_record(), make_config(), self.schedule), []
        )

    def test_no_schedule_reports_gap(self):
        record = make_record(
            service_lines=(ServiceLine(cpt="99284", charge_cents=1000),)
        )
        [finding] = rule_mpfs_pricing(record, make_config(), None)
        self.assertEqual(finding.code, "MPFS-DATA")

    def test_variance_flagged(self):
        record = make_record(
            service_lines=(ServiceLine(cpt="99284", charge_cents=25000),)
        )
        [finding] = rule_mpfs_pricing(record, make_config(), self.schedule)
        self.assertEqual(finding.code, "MPFS-VARIANCE")
        self.assertEqual(finding.facts["variance_multiple"], "2.50")

    def test_units_multiply_benchmark(self):
        record = make_record(
            service_lines=(
                ServiceLine(cpt="99284", units=2, charge_cents=30000),
            )
        )
        [finding] = rule_mpfs_pricing(record, make_config(), self.schedule)
        self.assertEqual(finding.code, "MPFS-OK")

    def test_unmapped_code_reports_gap(self):
        record = make_record(
            service_lines=(ServiceLine(cpt="00000", charge_cents=1000),)
        )
        [finding] = rule_mpfs_pricing(record, make_config(), self.schedule)
        self.assertEqual(finding.code, "MPFS-UNMAPPED")

    def test_fee_schedule_validation(self):
        with self.assertRaises(ValueError):
            FeeSchedule.from_mapping({"99284": 0})
        with self.assertRaises(ValueError):
            FeeSchedule.from_mapping({})
        schedule = FeeSchedule.from_mapping({" 99284 ": 100})
        self.assertEqual(schedule.rate_for("99284"), 100)


class AuditConfigTests(unittest.TestCase):
    def test_datetime_is_not_a_date(self):
        with self.assertRaises(ValueError):
            AuditConfig(as_of=dt.datetime(2024, 1, 1))

    def test_cost_share_ceiling_range(self):
        with self.assertRaises(ValueError):
            AuditConfig(as_of=AS_OF, nsa_cost_share_ceiling=Decimal("1.5"))

    def test_pricing_multiple_range(self):
        with self.assertRaises(ValueError):
            AuditConfig(as_of=AS_OF, mpfs_review_multiple=Decimal("0.5"))

    def test_wait_days_positive(self):
        with self.assertRaises(ValueError):
            AuditConfig(as_of=AS_OF, eca_wait_days=0)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.sanitizer = PiiSanitizer(bytes.fromhex("5f" * 32))

    def pii_record(self) -> ClaimRecord:
        return ClaimRecord.from_dict(
            {
                "record_id": "R-PII-1",
                "source_type": "collection_letter",
                "patient": {"name": "Jane Doe", "ssn": "123-45-6789"},
                "provider": {
                    "name": "Keystone Hospital",
                    "nonprofit_hospital": True,
                    "emergency_services": True,
                    "network_status": "out_of_network",
                },
                "debt": {
                    "date_of_service": "2019-01-01",
                    "statement_date": "2023-01-01",
                    "eca_date": "2023-02-01",
                    "collection_agency": "Agency",
                },
                "service_lines": [
                    {
                        "cpt": "99284",
                        "charge_cents": 90000,
                        "allowed_cents": 30000,
                        "patient_resp_cents": 60000,
                    }
                ],
            },
            self.sanitizer,
        )

    def test_markdown_is_pii_free_and_complete(self):
        report = AuditEngine(make_config()).audit(self.pii_record())
        markdown = report.to_markdown()
        self.assertNotIn("Jane Doe", markdown)
        self.assertNotIn("123-45-6789", markdown)
        self.assertIn("# Forensic audit summary -- R-PII-1", markdown)
        self.assertIn("not legal advice", markdown)
        codes = [finding.code for finding in report.findings]
        self.assertIn("SOL-EXPIRED", codes)
        self.assertIn("NSA-BALANCE-BILLING", codes)
        self.assertIn("501R-ECA-PREMATURE", codes)

    def test_report_dict_is_json_serializable(self):
        report = AuditEngine(make_config()).audit(self.pii_record())
        payload = report.to_dict()
        self.assertEqual(payload["record_id"], "R-PII-1")
        self.assertEqual(payload["as_of"], AS_OF.isoformat())
        self.assertIn("counts", payload)
        self.assertTrue(payload["findings"])
        json.dumps(payload)

    def test_reports_are_deterministic(self):
        record = self.pii_record()
        engine = AuditEngine(make_config())
        self.assertEqual(engine.audit(record).to_dict(), engine.audit(record).to_dict())

    def test_audit_many(self):
        records = [
            self.pii_record(),
            make_record(record_id="R-2", debt=DebtSnapshot(principal_cents=1)),
        ]
        reports = AuditEngine(make_config()).audit_many(records)
        self.assertEqual([report.record_id for report in reports], ["R-PII-1", "R-2"])


if __name__ == "__main__":
    unittest.main()
