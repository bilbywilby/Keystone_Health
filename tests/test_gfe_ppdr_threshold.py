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


if __name__ == "__main__":
    unittest.main()
