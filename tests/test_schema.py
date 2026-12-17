"""Unit tests for the intake schema and PII sanitizer."""

from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from schema import (
    KEY_ENV_VAR,
    PII_FIELDS,
    ClaimRecord,
    EcaType,
    PatientIdentity,
    PiiKeyError,
    PiiRef,
    PiiSanitizer,
    SchemaError,
    SourceType,
    load_key_from_env,
    load_key_from_file,
    parse_records,
)

KEY = bytes.fromhex("5f" * 32)
OTHER_KEY = bytes.fromhex("a1" * 32)


def raw_record(**overrides):
    """A complete, PII-bearing intake record used across tests."""
    record = {
        "record_id": "REC-0001",
        "source_type": "collection_letter",
        "patient": {
            "name": "Jane Q. Doe",
            "dob": "1980-01-02",
            "ssn": "123-45-6789",
            "mrn": "MRN-42",
            "address": "12 Elm St",
            "state": "pa",
        },
        "provider": {
            "name": "Keystone Health",
            "npi": "1234567893",
            "facility_type": "hospital",
            "nonprofit_hospital": True,
            "emergency_services": False,
            "network_status": "in_network",
            "state": "PA",
        },
        "payer": {
            "name": "Acme Insurance",
            "plan_type": "commercial",
            "member_id": "M-99",
        },
        "debt": {
            "principal_cents": 123456,
            "interest_cents": 500,
            "fees_cents": 2500,
            "current_balance_cents": 126456,
            "date_of_service": "2024-03-01",
            "statement_date": "2024-04-01",
            "date_first_delinquency": "2024-05-01",
            "last_payment_date": None,
            "itemized_statement_provided": True,
            "validation_notice_sent": "2024-06-01",
            "collection_agency": "Example Collections LLC",
            "initial_communication_date": "2024-05-15",
            "eca_date": "2024-07-01",
            "eca_type": "credit_reporting",
            "financial_assistance_application_date": None,
            "financial_assistance_pending": False,
        },
        "service_lines": [
            {
                "cpt": "99284",
                "modifier": None,
                "description": "Emergency department visit",
                "units": 1,
                "charge_cents": "1,234.56",
                "allowed_cents": 80000,
                "patient_resp_cents": 123456,
                "date_of_service": "2024-03-01",
            }
        ],
        "received_at": "2024-07-01",
    }
    record.update(overrides)
    return record


class PiiSanitizerTests(unittest.TestCase):
    def setUp(self):
        self.sanitizer = PiiSanitizer(KEY)

    def test_ssn_formatting_does_not_break_joinability(self):
        self.assertEqual(
            self.sanitizer.tokenize("patient.ssn", "123-45-6789"),
            self.sanitizer.tokenize("patient.ssn", "123456789"),
        )

    def test_name_normalization(self):
        self.assertEqual(
            self.sanitizer.tokenize("patient.name", "  Jane   Q. DOE "),
            self.sanitizer.tokenize("patient.name", "jane q. doe"),
        )

    def test_dob_formats(self):
        self.assertEqual(
            self.sanitizer.tokenize("patient.dob", "01/02/1980"),
            self.sanitizer.tokenize("patient.dob", "1980-01-02"),
        )

    def test_member_id_normalization(self):
        self.assertEqual(
            self.sanitizer.tokenize("payer.member_id", " m 99 "),
            self.sanitizer.tokenize("payer.member_id", "M99"),
        )

    def test_field_domain_separation(self):
        self.assertNotEqual(
            self.sanitizer.tokenize("patient.name", "jane doe"),
            self.sanitizer.tokenize("patient.address", "jane doe"),
        )

    def test_key_separation(self):
        self.assertNotEqual(
            self.sanitizer.tokenize("patient.name", "jane doe"),
            PiiSanitizer(OTHER_KEY).tokenize("patient.name", "jane doe"),
        )

    def test_tokens_are_prefixed_and_deterministic(self):
        first = self.sanitizer.tokenize("patient.ssn", "123-45-6789")
        second = self.sanitizer.tokenize("patient.ssn", "123-45-6789")
        self.assertEqual(first, second)
        self.assertTrue(first.token.startswith("pii:v1:"))
        self.assertEqual(str(first), first.token)
        self.assertIsInstance(first, PiiRef)

    def test_short_key_rejected(self):
        with self.assertRaises(PiiKeyError):
            PiiSanitizer(b"too-short")

    def test_non_bytes_key_rejected(self):
        with self.assertRaises(PiiKeyError):
            PiiSanitizer("a" * 32)  # type: ignore[arg-type]

    def test_empty_value_rejected(self):
        with self.assertRaises(ValueError):
            self.sanitizer.tokenize("patient.ssn", "   ")

    def test_invalid_token_length_rejected(self):
        with self.assertRaises(ValueError):
            PiiSanitizer(KEY, token_hex_length=8)

    def test_repr_does_not_leak_key(self):
        self.assertNotIn(KEY.hex(), repr(self.sanitizer))

    def test_env_key_loading(self):
        with mock.patch.dict(os.environ, {KEY_ENV_VAR: KEY.hex()}):
            self.assertEqual(load_key_from_env(), KEY)
            self.assertEqual(
                PiiSanitizer.from_env().tokenize("patient.name", "jane doe"),
                self.sanitizer.tokenize("patient.name", "jane doe"),
            )

    def test_env_key_missing_and_malformed(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(PiiKeyError):
                load_key_from_env()
        with mock.patch.dict(os.environ, {KEY_ENV_VAR: "not-hex"}):
            with self.assertRaises(PiiKeyError):
                load_key_from_env()

    def test_key_file_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            key_path = Path(tmp) / "hmac.key"
            key_path.write_text(KEY.hex(), encoding="ascii")
            os.chmod(key_path, 0o600)
            self.assertEqual(load_key_from_file(key_path), KEY)
            os.chmod(key_path, 0o640)
            with self.assertRaises(PiiKeyError):
                load_key_from_file(key_path)


class ClaimRecordTests(unittest.TestCase):
    def setUp(self):
        self.sanitizer = PiiSanitizer(KEY)

    def parse(self, raw):
        return ClaimRecord.from_dict(raw, self.sanitizer)

    def assert_schema_error(self, raw, path):
        with self.assertRaises(SchemaError) as ctx:
            self.parse(raw)
        self.assertEqual(ctx.exception.path, path)

    def test_full_record_parses(self):
        record = self.parse(raw_record())
        self.assertEqual(record.record_id, "REC-0001")
        self.assertEqual(record.source_type, SourceType.COLLECTION_LETTER)
        self.assertIsInstance(record.patient.ssn, PiiRef)
        self.assertEqual(record.patient.state, "PA")
        self.assertEqual(record.provider.state, "PA")
        self.assertEqual(record.debt.principal_cents, 123456)
        self.assertEqual(
            record.debt.date_of_service, dt.date(2024, 3, 1)
        )
        self.assertEqual(record.debt.eca_type, EcaType.CREDIT_REPORTING)
        self.assertEqual(record.service_lines[0].charge_cents, 123456)
        self.assertEqual(record.received_at, dt.date(2024, 7, 1))

    def test_minimal_record(self):
        record = self.parse({"record_id": "MIN-1", "source_type": "eob"})
        self.assertIsNone(record.patient)
        self.assertIsNone(record.debt)
        self.assertEqual(record.service_lines, ())

    def test_no_raw_pii_in_repr_or_safe_export(self):
        record = self.parse(raw_record())
        exported = json.dumps(record.to_safe_dict())
        text = repr(record) + exported
        for raw in (
            "Jane Q. Doe",
            "123-45-6789",
            "1980-01-02",
            "MRN-42",
            "M-99",
            "12 Elm St",
        ):
            self.assertNotIn(raw, text)
        self.assertIn("pii:v1:", exported)
        # The export is valid JSON and round-trips.
        self.assertEqual(json.loads(record.to_json()), record.to_safe_dict())

    def test_joinability_across_documents(self):
        first = self.parse(raw_record(record_id="A"))
        second = self.parse(raw_record(record_id="B"))
        self.assertEqual(first.patient.name, second.patient.name)
        self.assertEqual(first.patient.ssn, second.patient.ssn)
        self.assertEqual(first.payer.member_id, second.payer.member_id)

    def test_key_rotation_breaks_joinability(self):
        first = self.parse(raw_record(record_id="A"))
        second = ClaimRecord.from_dict(
            raw_record(record_id="B"), PiiSanitizer(OTHER_KEY)
        )
        self.assertNotEqual(first.patient.ssn, second.patient.ssn)

    def test_tokens_independent_of_parse_path(self):
        direct = PatientIdentity.from_dict(
            {"ssn": "123-45-6789"}, self.sanitizer, path="somewhere.else"
        )
        record = self.parse(raw_record())
        self.assertEqual(direct.ssn, record.patient.ssn)

    def test_absent_sentinels_are_not_hashed(self):
        record = self.parse(
            raw_record(patient={"name": "N/A", "ssn": "unknown", "dob": ""})
        )
        self.assertIsNone(record.patient.name)
        self.assertIsNone(record.patient.ssn)
        self.assertIsNone(record.patient.dob)

    def test_missing_record_id(self):
        raw = raw_record()
        del raw["record_id"]
        self.assert_schema_error(raw, "record.record_id")

    def test_missing_source_type(self):
        raw = raw_record()
        del raw["source_type"]
        self.assert_schema_error(raw, "record.source_type")

    def test_unknown_top_level_field(self):
        with self.assertRaises(SchemaError) as ctx:
            self.parse(raw_record(mystery=1))
        self.assertIn("mystery", str(ctx.exception))

    def test_unknown_nested_field(self):
        raw = raw_record()
        raw["patient"]["nickname"] = "Janie"
        self.assert_schema_error(raw, "record.patient")

    def test_float_money_rejected(self):
        raw = raw_record()
        raw["debt"]["principal_cents"] = 12.34
        self.assert_schema_error(raw, "record.debt.principal_cents")

    def test_negative_money_rejected(self):
        raw = raw_record()
        raw["debt"]["fees_cents"] = -1
        self.assert_schema_error(raw, "record.debt.fees_cents")

    def test_boolean_money_rejected(self):
        raw = raw_record()
        raw["debt"]["interest_cents"] = True
        self.assert_schema_error(raw, "record.debt.interest_cents")

    def test_money_with_three_decimals_rejected(self):
        raw = raw_record()
        raw["debt"]["principal_cents"] = "10.005"
        self.assert_schema_error(raw, "record.debt.principal_cents")

    def test_bad_date_rejected(self):
        raw = raw_record()
        raw["debt"]["statement_date"] = "04/01/2024"
        self.assert_schema_error(raw, "record.debt.statement_date")

    def test_datetime_rejected_as_date(self):
        raw = raw_record()
        raw["received_at"] = dt.datetime(2024, 7, 1, 12, 0)
        self.assert_schema_error(raw, "record.received_at")

    def test_bad_enum_rejected(self):
        raw = raw_record(source_type="fax")
        self.assert_schema_error(raw, "record.source_type")

    def test_invalid_npi_rejected(self):
        raw = raw_record()
        raw["provider"]["npi"] = "123"
        self.assert_schema_error(raw, "record.provider.npi")

    def test_bad_state_rejected(self):
        raw = raw_record()
        raw["patient"]["state"] = "Pennsylvania"
        self.assert_schema_error(raw, "record.patient.state")

    def test_service_lines_must_be_array(self):
        raw = raw_record()
        raw["service_lines"] = {"cpt": "99284"}
        self.assert_schema_error(raw, "record.service_lines")

    def test_service_line_requires_cpt(self):
        raw = raw_record()
        raw["service_lines"][0].pop("cpt")
        self.assert_schema_error(raw, "record.service_lines[0].cpt")

    def test_service_line_units_must_be_positive(self):
        raw = raw_record()
        raw["service_lines"][0]["units"] = 0
        self.assert_schema_error(raw, "record.service_lines[0].units")

    def test_pii_registry_is_complete(self):
        self.assertEqual(
            set(PII_FIELDS),
            {
                "patient.name",
                "patient.dob",
                "patient.ssn",
                "patient.mrn",
                "patient.address",
                "payer.member_id",
            },
        )


class BatchParsingTests(unittest.TestCase):
    def setUp(self):
        self.sanitizer = PiiSanitizer(KEY)

    def test_batch_object(self):
        records = parse_records(
            {"records": [raw_record(record_id="A"), raw_record(record_id="B")]},
            self.sanitizer,
        )
        self.assertEqual([record.record_id for record in records], ["A", "B"])

    def test_bare_array(self):
        records = parse_records(
            [raw_record(record_id="A")], self.sanitizer
        )
        self.assertEqual(len(records), 1)

    def test_batch_rejects_unknown_key(self):
        with self.assertRaises(SchemaError):
            parse_records(
                {"records": [], "extra": True}, self.sanitizer
            )

    def test_batch_error_path_includes_index(self):
        with self.assertRaises(SchemaError) as ctx:
            parse_records(
                {"records": [raw_record(), {"record_id": "B"}]},
                self.sanitizer,
            )
        self.assertEqual(ctx.exception.path, "records[1].source_type")


if __name__ == "__main__":
    unittest.main()
