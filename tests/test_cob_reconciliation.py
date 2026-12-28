"""Unit tests for COB Loop 2430 reconciliation invariants and mutations."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.cob_reconcile import (  # noqa: E402
    ERR_CLAIM_BALANCE,
    ERR_LINE_BALANCE,
    reconcile_claim,
)
from src.cob_fixtures import (  # noqa: E402
    make_3payer_balanced_claim,
    make_split_recoupment_claim,
    mutate_svd_paid,
)


class TestCobLoop2430(unittest.TestCase):
    def test_3payer_balanced_zero_variance(self) -> None:
        claim = make_3payer_balanced_claim()
        self.assertEqual(reconcile_claim(claim), [])

    def test_split_recoupment_zero_variance(self) -> None:
        claim = make_split_recoupment_claim()
        self.assertEqual(reconcile_claim(claim), [])

    def test_mutated_svd_triggers_hard_mismatch(self) -> None:
        base = make_3payer_balanced_claim()
        mutated = mutate_svd_paid(base, seed=20261228, delta_cents=250)
        violations = reconcile_claim(mutated, rounding_tolerance_cents=0)
        codes = {v.code for v in violations}
        self.assertIn(ERR_LINE_BALANCE, codes)
        self.assertIn(ERR_CLAIM_BALANCE, codes)

    def test_penny_rounding_tolerance(self) -> None:
        base = make_3payer_balanced_claim()
        mutated = mutate_svd_paid(base, seed=42, delta_cents=1)
        # Strict check fails
        self.assertTrue(reconcile_claim(mutated, rounding_tolerance_cents=0))
        # 1-cent tolerance passes
        self.assertEqual(reconcile_claim(mutated, rounding_tolerance_cents=1), [])


if __name__ == "__main__":
    unittest.main()
