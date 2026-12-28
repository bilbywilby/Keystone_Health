"""Multiline COB Loop 2430 claim fixtures (balanced & mutation helpers)."""
from __future__ import annotations

import random
from typing import Tuple

from src.cob_reconcile import CasAdjustment, ClaimFixture, ServiceLine, SvdSegment


def make_3payer_balanced_claim() -> ClaimFixture:
    """3-payer (Primary + Secondary + Tertiary) multiline claim summing to zero variance."""
    line1 = ServiceLine(
        line_id="L1",
        charge_cents=25000,
        svd_segments=(
            SvdSegment(
                payer_id="PAYER_PRI",
                sequence=1,
                service_line_id="L1",
                paid_cents=15000,
                adjustments=(CasAdjustment("CO", "45", 5000),),
                allowed_cents=20000,
            ),
            SvdSegment(
                payer_id="PAYER_SEC",
                sequence=2,
                service_line_id="L1",
                paid_cents=4000,
                adjustments=(),
                allowed_cents=20000,
            ),
            SvdSegment(
                payer_id="PAYER_TER",
                sequence=3,
                service_line_id="L1",
                paid_cents=1000,
                adjustments=(),
                allowed_cents=20000,
            ),
        ),
    )
    line2 = ServiceLine(
        line_id="L2",
        charge_cents=10000,
        svd_segments=(
            SvdSegment(
                payer_id="PAYER_PRI",
                sequence=1,
                service_line_id="L2",
                paid_cents=7000,
                adjustments=(CasAdjustment("CO", "45", 1000),),
                allowed_cents=8000,
            ),
            SvdSegment(
                payer_id="PAYER_SEC",
                sequence=2,
                service_line_id="L2",
                paid_cents=1500,
                adjustments=(CasAdjustment("PR", "2", 500),),
                allowed_cents=8000,
            ),
        ),
    )
    return ClaimFixture(claim_id="CLM-3PAY-001", total_charge_cents=35000, lines=(line1, line2))


def make_split_recoupment_claim() -> ClaimFixture:
    """Split-line recoupment where a negative CAS reversal hits only one SVC line."""
    line1 = ServiceLine(
        line_id="L1",
        charge_cents=12000,
        svd_segments=(
            SvdSegment(
                payer_id="PAYER_PRI",
                sequence=1,
                service_line_id="L1",
                paid_cents=10000,
                adjustments=(CasAdjustment("CO", "45", 2000),),
            ),
            SvdSegment(
                payer_id="PAYER_PRI",
                sequence=2,
                service_line_id="L1",
                paid_cents=-3000,
                adjustments=(CasAdjustment("OA", "23", 3000),),
            ),
        ),
    )
    line2 = ServiceLine(
        line_id="L2",
        charge_cents=8000,
        svd_segments=(
            SvdSegment(
                payer_id="PAYER_PRI",
                sequence=1,
                service_line_id="L2",
                paid_cents=6400,
                adjustments=(CasAdjustment("PR", "2", 1600),),
            ),
        ),
    )
    return ClaimFixture(claim_id="CLM-RECOUP-001", total_charge_cents=20000, lines=(line1, line2))


def mutate_svd_paid(claim: ClaimFixture, seed: int, delta_cents: int) -> ClaimFixture:
    """Deterministically perturb one SVD paid amount to test mutation detection."""
    rng = random.Random(seed)
    line_idx = rng.randrange(len(claim.lines))
    target_line = claim.lines[line_idx]
    svd_idx = rng.randrange(len(target_line.svd_segments))
    old_svd = target_line.svd_segments[svd_idx]
    new_svd = SvdSegment(
        payer_id=old_svd.payer_id,
        sequence=old_svd.sequence,
        service_line_id=old_svd.service_line_id,
        paid_cents=old_svd.paid_cents + delta_cents,
        adjustments=old_svd.adjustments,
        allowed_cents=old_svd.allowed_cents,
    )
    new_svds: Tuple[SvdSegment, ...] = (
        target_line.svd_segments[:svd_idx] + (new_svd,) + target_line.svd_segments[svd_idx + 1 :]
    )
    new_line = ServiceLine(line_id=target_line.line_id, charge_cents=target_line.charge_cents, svd_segments=new_svds)
    new_lines = claim.lines[:line_idx] + (new_line,) + claim.lines[line_idx + 1 :]
    return ClaimFixture(
        claim_id=claim.claim_id,
        total_charge_cents=claim.total_charge_cents,
        lines=new_lines,
        mutation_seed=seed,
    )
