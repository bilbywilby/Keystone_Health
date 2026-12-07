"""Unit tests for YAML config loading and JSON/CSV intake."""

from __future__ import annotations

import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.config_loader import load_audit_config
from med_audit.intake import parse_csv_claims, parse_json_claims
from med_audit.models import to_decimal


class TestConfigAndIntake(unittest.TestCase):
    def test_load_audit_yaml_config(self) -> None:
        cfg = load_audit_config()
        self.assertEqual(cfg["framework"]["currency"], "USD")
        self.assertEqual(cfg["risk_bands"]["critical"]["min_score"], 75)
        self.assertEqual(cfg["statutory_limits"]["pa_sol"]["contract_years"], 4)
        self.assertEqual(cfg["statutory_limits"]["irs_501r"]["eca_moratorium_days"], 120)
        self.assertEqual(cfg["statutory_limits"]["irs_501r"]["fap_application_window_days"], 240)
        self.assertEqual(cfg["statutory_limits"]["no_surprises_act"]["open_negotiation_business_days"], 30)
        self.assertEqual(cfg["statutory_limits"]["no_surprises_act"]["idr_max_batch_items"], 50)
        self.assertEqual(cfg["statutory_limits"]["no_surprises_act"]["top_state_languages_required"], 15)

    def test_decimal_conversion_precision(self) -> None:
        self.assertEqual(to_decimal("$1,234.567"), Decimal("1234.57"))
        self.assertEqual(to_decimal("0.1") + to_decimal("0.2"), Decimal("0.30"))

    def test_sample_json_and_csv_intake(self) -> None:
        json_text = (ROOT_DIR / "data" / "sample_cases.json").read_text(encoding="utf-8")
        json_claims = parse_json_claims(json_text)
        self.assertEqual(len(json_claims), 5)
        self.assertEqual(json_claims[0].case_id, "PA-FDCPA-001")
        self.assertEqual(json_claims[2].duplicate_or_unbundled_charges, Decimal("350.00"))

        csv_text = (ROOT_DIR / "data" / "sample_claims.csv").read_text(encoding="utf-8")
        csv_claims = parse_csv_claims(csv_text)
        self.assertEqual(len(csv_claims), 2)
        self.assertEqual(csv_claims[0].case_id, "CSV-CASE-01")
        self.assertTrue(csv_claims[0].threatened_lawsuit_on_time_barred)
        self.assertTrue(csv_claims[1].hospital_tax_exempt_501c3)


if __name__ == "__main__":
    unittest.main()
