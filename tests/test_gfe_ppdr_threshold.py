import importlib.util
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = REPO_ROOT / "scripts" / "gfe_ppdr_threshold.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("gfe_ppdr_threshold", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestGfePpdrThreshold(unittest.TestCase):
    def test_exact_400_boundary_and_per_provider_no_pooling(self):
        m = load_mod()
        gfe = [
            {"provider_id": "prov_a", "cpt_code": "99214", "estimated_cents": 10000},
            {"provider_id": "prov_b", "cpt_code": "45378", "estimated_cents": 10000},
        ]
        claims = [
            {"provider_id": "prov_a", "cpt_code": "99214", "billed_cents": 35000},  # +250
            {"provider_id": "prov_b", "cpt_code": "45378", "billed_cents": 35000},  # +250
        ]
        out = m.evaluate_gfe_ppdr_threshold(claim_lines=claims, gfe_items=gfe)
        self.assertEqual(out["delta_cents"], 50000)
        self.assertFalse(out["ppdr_eligible"])  # no single provider >= 40000

        exact = m.evaluate_gfe_ppdr_threshold(
            claim_lines=[{"provider_id": "prov_a", "cpt_code": "27447", "billed_cents": 140000}],
            gfe_items=[{"provider_id": "prov_a", "cpt_code": "27447", "estimated_cents": 100000}],
        )
        under = m.evaluate_gfe_ppdr_threshold(
            claim_lines=[{"provider_id": "prov_a", "cpt_code": "27447", "billed_cents": 139999}],
            gfe_items=[{"provider_id": "prov_a", "cpt_code": "27447", "estimated_cents": 100000}],
        )
        self.assertTrue(exact["ppdr_eligible"])
        self.assertFalse(under["ppdr_eligible"])

    def test_120_day_filing_window_boundaries(self):
        m = load_mod()
        gfe = [{"provider_id": "prov_a", "cpt_code": "27447", "estimated_cents": 100000}]
        claims = [{"provider_id": "prov_a", "cpt_code": "27447", "billed_cents": 150000}]

        res_day_120 = m.evaluate_gfe_ppdr_threshold(claim_lines=claims, gfe_items=gfe, initial_bill_date="2026-01-01", evaluation_date="2026-05-01")
        fw = res_day_120["providers"]["prov_a"]["filing_window"]
        self.assertEqual(fw["filing_deadline_date"], "2026-05-01")
        self.assertEqual(fw["days_elapsed"], 120)
        self.assertEqual(fw["days_remaining"], 0)
        self.assertTrue(fw["within_filing_window"])
        self.assertEqual(fw["status"], "WITHIN_WINDOW")
        self.assertTrue(res_day_120["ppdr_eligible"])

        res_day_121 = m.evaluate_gfe_ppdr_threshold(claim_lines=claims, gfe_items=gfe, initial_bill_date="2026-01-01", evaluation_date="2026-05-02")
        fw2 = res_day_121["providers"]["prov_a"]["filing_window"]
        self.assertEqual(fw2["days_elapsed"], 121)
        self.assertEqual(fw2["days_remaining"], -1)
        self.assertFalse(fw2["within_filing_window"])
        self.assertEqual(fw2["status"], "EXPIRED")
        self.assertFalse(res_day_121["ppdr_eligible"])

    def test_missing_and_per_provider_bill_dates(self):
        m = load_mod()
        gfe = [
            {"provider_id": "prov_a", "cpt_code": "99214", "estimated_cents": 10000},
            {"provider_id": "prov_b", "cpt_code": "45378", "estimated_cents": 10000},
        ]
        claims = [
            {"provider_id": "prov_a", "cpt_code": "99214", "billed_cents": 60000, "initial_bill_date": "2026-01-01"},
            {"provider_id": "prov_b", "cpt_code": "45378", "billed_cents": 60000},
        ]
        out = m.evaluate_gfe_ppdr_threshold(claim_lines=claims, gfe_items=gfe, evaluation_date="2026-06-01")
        self.assertFalse(out["providers"]["prov_a"]["ppdr_eligible"])
        self.assertEqual(out["providers"]["prov_a"]["filing_window"]["status"], "EXPIRED")
        self.assertEqual(out["providers"]["prov_b"]["filing_window"]["status"], "MISSING_BILL_DATE")
        self.assertTrue(out["providers"]["prov_b"]["threshold_met"])


if __name__ == "__main__":
    unittest.main()
