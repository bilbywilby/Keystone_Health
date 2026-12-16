from __future__ import annotations

import unittest
from datetime import date
from typing import Any

from src.carc_rule_layer import _evaluate_claim_findings, _parse_service_date


def _call_evaluate_claim(service_date: object) -> Any:
    """Adapt this wrapper to match _evaluate_claim_findings's exact parameters."""
    claim = {"service_date": service_date}
    return _evaluate_claim_findings(claim)


class EvaluateClaimServiceDateValidationTestCase(unittest.TestCase):
    def test_missing_and_blank_service_dates_raise_value_error(self) -> None:
        for bad_date in (None, "", "   ", "\t\r\n"):
            with self.subTest(service_date=bad_date):
                with self.assertRaises(ValueError):
                    _call_evaluate_claim(bad_date)

    def test_malformed_and_non_string_service_dates_raise_value_error(self) -> None:
        bad_dates = [
            "05/10/2025",
            "2025/05/10",
            "2025-13-01",
            "2025-02-29",
            "2025-04-31",
            "2025-5-1",
            "20250510",
            "not-a-date",
            12345,
            ["2025-05-10"],
            {"service_date": "2025-05-10"},
        ]
        for bad_date in bad_dates:
            with self.subTest(service_date=bad_date):
                with self.assertRaises(ValueError):
                    _call_evaluate_claim(bad_date)

    def test_valid_iso_service_date_succeeds(self) -> None:
        result = _call_evaluate_claim("2025-05-10")
        self.assertIsNotNone(result)
