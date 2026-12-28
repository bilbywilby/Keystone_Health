#!/usr/bin/env python3
"""Unit tests for the deterministic appeal packet compiler."""

from __future__ import annotations

import copy
import json
import pathlib
import unittest

from appeal_packet_compiler import (
    SCHEMA_VERSION,
    AppealPacketError,
    compile_appeal_packet,
)

FIXTURE_PATH = pathlib.Path(__file__).parent / "fixtures" / "appeal_packet_template.json"


class TestAppealPacketCompiler(unittest.TestCase):
    def setUp(self) -> None:
        self.template = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_compile_is_deterministic_and_computes_mail_offset(self) -> None:
        first = compile_appeal_packet(self.template)
        second = compile_appeal_packet(copy.deepcopy(self.template))

        self.assertEqual(first.schema_version, SCHEMA_VERSION)
        self.assertEqual(first.digest_sha256, second.digest_sha256)
        self.assertEqual(first.to_json(), second.to_json())

        # notice_date (2026-11-01) + 60 days + 5 mail offset = 2027-01-05
        self.assertEqual(first.payload["dates"]["internal_appeal_due"], "2027-01-05")
        # notice_date (2026-11-01) + 10 days + 5 mail offset = 2026-11-16
        self.assertEqual(first.payload["dates"]["aid_paid_pending_due"], "2026-11-16")

    def test_locale_override_switches_sections_to_spanish(self) -> None:
        compiled = compile_appeal_packet(self.template, locale="es")
        self.assertEqual(compiled.locale, "es")
        self.assertEqual(compiled.payload["sections"][0]["title"], "Resumen de la Apelación")

    def test_rejects_binary_float_in_financials(self) -> None:
        bad = copy.deepcopy(self.template)
        bad["packet"]["financials"]["billed_amount"] = 450.0
        with self.assertRaises(AppealPacketError):
            compile_appeal_packet(bad)

    def test_rejects_unpseudonymized_case_id(self) -> None:
        bad = copy.deepcopy(self.template)
        bad["packet"]["case_pseudonym"] = "RAW-PATIENT-SSN-123"
        with self.assertRaises(AppealPacketError):
            compile_appeal_packet(bad)

    def test_rejects_chronology_inversion(self) -> None:
        bad = copy.deepcopy(self.template)
        bad["packet"]["filing_date"] = "2026-10-01"
        with self.assertRaises(AppealPacketError):
            compile_appeal_packet(bad)

    def test_rejects_unsupported_schema_version(self) -> None:
        bad = copy.deepcopy(self.template)
        bad["schema_version"] = "0.9"
        with self.assertRaises(AppealPacketError):
            compile_appeal_packet(bad)


if __name__ == "__main__":
    unittest.main()