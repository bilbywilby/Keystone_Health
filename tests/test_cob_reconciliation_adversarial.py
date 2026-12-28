"""Adversarial/hostile COB Loop 2430 fixtures (stdlib-only, deterministic)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.cob_reconcile import (  # noqa: E402
    ERR_CLAIM_BALANCE,
    ERR_DUPLICATE_PAYER_SEQ,
    ERR_LINE_BALANCE,
    ERR_MISSING_SVD,
    CasAdjustment,
    ClaimFixture,
    ServiceLine,
    SvdSegment,
    reconcile_claim,
)
from src.cob_fixtures import make_3payer_balanced_claim, mutate_svd_paid  # noqa: E402


class TestCobAdversarial(unittest.TestCase):
    def test_missing_svd_is_fail_closed(self) -> None:
        claim = ClaimFixture("CLM-NOSVD", 1000, (ServiceLine("L1", 1000, ()),))
        codes = {v.code for v in reconcile_claim(claim)}
        self.assertIn(ERR_MISSING_SVD, codes)

    def test_duplicate_payer_sequence_detected(self) -> None:
        line = ServiceLine(
            "L1",
            1000,
            (
                SvdSegment("A", 1, "L1", 700, (CasAdjustment("CO", "45", 300),)),
                SvdSegment("B", 1, "L1", 0, ()),
            ),
        )
        codes = {v.code for v in reconcile_claim(ClaimFixture("CLM-DUPSEQ", 1000, (line,)))}
        self.assertIn(ERR_DUPLICATE_PAYER_SEQ, codes)

    def test_zero_width_ids_do_not_crash_and_variance_still_detected(self) -> None:
        zw = "CLM\u200bZERO"
        line = ServiceLine(
            "L\u200b1",
            1000,
            (SvdSegment("P\u200bA", 1, "L\u200b1", 900, (CasAdjustment("CO", "45", 50),)),),
        )
        violations = reconcile_claim(ClaimFixture(zw, 1000, (line,)))
        self.assertTrue(any(v.code == ERR_LINE_BALANCE for v in violations))
        self.assertTrue(any(v.claim_id == zw for v in violations))

    def test_header_line_sum_mismatch_surfaces_claim_balance(self) -> None:
        line = ServiceLine("L1", 1000, (SvdSegment("P", 1, "L1", 1000, ()),))
        # header says 1200 but line says 1000
        violations = reconcile_claim(ClaimFixture("CLM-HDR", 1200, (line,)))
        self.assertTrue(any(v.code == ERR_CLAIM_BALANCE for v in violations))

    def test_negative_recoupment_only_affects_target_line(self) -> None:
        line1 = ServiceLine(
            "L1",
            12000,
            (
                SvdSegment("PAYER_PRI", 1, "L1", 10000, (CasAdjustment("CO", "45", 2000),)),
                SvdSegment("PAYER_PRI", 2, "L1", -3000, (CasAdjustment("OA", "23", 3000),)),
            ),
        )
        line2 = ServiceLine("L2", 8000, (SvdSegment("PAYER_PRI", 1, "L2", 6400, (CasAdjustment("PR", "2", 1600),)),))
        claim = ClaimFixture("CLM-RECOUP-ADV", 20000, (line1, line2))
        self.assertEqual(reconcile_claim(claim), [])

    def test_rounding_boundary(self) -> None:
        base = make_3payer_balanced_claim()
        # 2-cent drift: fails at tol=1, passes at tol=2
        mutated = mutate_svd_paid(base, seed=42, delta_cents=2)
        self.assertTrue(reconcile_claim(mutated, rounding_tolerance_cents=1))
        self.assertEqual(reconcile_claim(mutated, rounding_tolerance_cents=2), [])

    def test_mutation_is_deterministic_by_seed(self) -> None:
        base = make_3payer_balanced_claim()
        a = mutate_svd_paid(base, seed=20261228, delta_cents=250)
        b = mutate_svd_paid(base, seed=20261228, delta_cents=250)
        self.assertEqual(a, b)
        self.assertNotEqual(reconcile_claim(a), [])


if __name__ == "__main__":
    unittest.main()
