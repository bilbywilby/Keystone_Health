"""COB order-invariance / replay tests (stdlib-only, deterministic)."""
from __future__ import annotations

import itertools
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.cob_fixtures import make_3payer_balanced_claim, make_split_recoupment_claim  # noqa: E402
from src.cob_reconcile import (  # noqa: E402
    CasAdjustment,
    ClaimFixture,
    ServiceLine,
    SvdSegment,
    reconcile_claim,
)


def _codes(violations):
    return sorted(v.code for v in violations)


class TestCobOrderInvariance(unittest.TestCase):
    def test_balanced_3payer_invariant_under_svd_permutations(self):
        base = make_3payer_balanced_claim()
        # Permute SVD segments within each line; totals must remain zero-variance.
        line0_perms = list(itertools.permutations(base.lines[0].svd_segments))
        line1_perms = list(itertools.permutations(base.lines[1].svd_segments))
        # bounded sample: full cartesian would be 6*2=12
        for svds0 in line0_perms:
            for svds1 in line1_perms:
                claim = ClaimFixture(
                    base.claim_id,
                    base.total_charge_cents,
                    (
                        ServiceLine(base.lines[0].line_id, base.lines[0].charge_cents, tuple(svds0)),
                        ServiceLine(base.lines[1].line_id, base.lines[1].charge_cents, tuple(svds1)),
                    ),
                )
                self.assertEqual(reconcile_claim(claim), [])

    def test_balanced_invariant_under_line_permutations(self):
        base = make_3payer_balanced_claim()
        for lines in itertools.permutations(base.lines):
            claim = ClaimFixture(base.claim_id, base.total_charge_cents, tuple(lines))
            self.assertEqual(reconcile_claim(claim), [])

    def test_duplicate_reversal_frame_does_not_change_balance(self):
        # Original payment + reversal pair nets out; duplicate of same pair should not.
        line = ServiceLine(
            "L1",
            10000,
            (
                SvdSegment("PAYER_PRI", 1, "L1", 8000, (CasAdjustment("CO", "45", 2000),)),
                SvdSegment("PAYER_PRI", 2, "L1", -8000, (CasAdjustment("CO", "45", -2000),)),
                SvdSegment("PAYER_PRI", 3, "L1", 8000, (CasAdjustment("CO", "45", 2000),)),
            ),
        )
        claim = ClaimFixture("CLM-REPLAY-001", 10000, (line,))
        self.assertEqual(reconcile_claim(claim), [])

    def test_out_of_order_arrival_same_result(self):
        base = make_split_recoupment_claim()
        # reverse SVD segments on line 0 (reversal arrives before original in file)
        l0 = base.lines[0]
        reordered = ServiceLine(l0.line_id, l0.charge_cents, tuple(reversed(l0.svd_segments)))
        claim = ClaimFixture(base.claim_id, base.total_charge_cents, (reordered, base.lines[1]))
        self.assertEqual(_codes(reconcile_claim(base)), _codes(reconcile_claim(claim)))
        self.assertEqual(reconcile_claim(claim), [])

    def test_partial_resubmission_missing_segment_detected(self):
        base = make_3payer_balanced_claim()
        # drop tertiary segment from line 0 -> underpaid/under-adjusted
        l0 = base.lines[0]
        partial = ServiceLine(l0.line_id, l0.charge_cents, l0.svd_segments[:2])
        claim = ClaimFixture(base.claim_id, base.total_charge_cents, (partial, base.lines[1]))
        codes = _codes(reconcile_claim(claim))
        self.assertIn("COB_LINE_BALANCE_MISMATCH", codes)
        self.assertIn("COB_CLAIM_BALANCE_MISMATCH", codes)


if __name__ == "__main__":
    unittest.main()
