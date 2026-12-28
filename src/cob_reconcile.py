"""Zero-dependency X12 837/835 COB Loop 2430 reconciliation engine."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple


# Failure codes
ERR_MISSING_SVD = "COB_MISSING_SVD"
ERR_LINE_BALANCE = "COB_LINE_BALANCE_MISMATCH"
ERR_CLAIM_BALANCE = "COB_CLAIM_BALANCE_MISMATCH"
ERR_ROUNDING_EXCEEDED = "COB_ROUNDING_TOLERANCE_EXCEEDED"
ERR_DUPLICATE_PAYER_SEQ = "COB_DUPLICATE_PAYER_SEQ"


@dataclass(frozen=True)
class CasAdjustment:
    group_code: str  # CO, PR, OA, PI, CR
    reason_code: str
    amount_cents: int


@dataclass(frozen=True)
class SvdSegment:
    payer_id: str
    sequence: int  # 1=Primary, 2=Secondary, 3=Tertiary
    service_line_id: str
    paid_cents: int
    adjustments: Tuple[CasAdjustment, ...]
    allowed_cents: int | None = None

    @property
    def total_adj_cents(self) -> int:
        return sum(a.amount_cents for a in self.adjustments)


@dataclass(frozen=True)
class ServiceLine:
    line_id: str
    charge_cents: int
    svd_segments: Tuple[SvdSegment, ...]


@dataclass(frozen=True)
class ClaimFixture:
    claim_id: str
    total_charge_cents: int
    lines: Tuple[ServiceLine, ...]
    mutation_seed: int | None = None


@dataclass(frozen=True)
class InvariantViolation:
    code: str
    claim_id: str
    line_id: str | None
    variance_cents: int
    message: str


def reconcile_line(claim_id: str, line: ServiceLine, rounding_tolerance_cents: int = 0) -> List[InvariantViolation]:
    """Verify Loop 2430 zero-balance invariant for a single SVC line.

    Invariant:
        charge_cents == sum(svd.paid_cents) + sum(svd.total_adj_cents)
    """
    violations: List[InvariantViolation] = []
    if not line.svd_segments:
        violations.append(
            InvariantViolation(
                code=ERR_MISSING_SVD,
                claim_id=claim_id,
                line_id=line.line_id,
                variance_cents=line.charge_cents,
                message="Service line has no Loop 2430 SVD segments.",
            )
        )
        return violations

    seen_seq: set[int] = set()
    total_paid = 0
    total_adj = 0
    for svd in line.svd_segments:
        if svd.sequence in seen_seq:
            violations.append(
                InvariantViolation(
                    code=ERR_DUPLICATE_PAYER_SEQ,
                    claim_id=claim_id,
                    line_id=line.line_id,
                    variance_cents=0,
                    message=f"Duplicate payer sequence {svd.sequence} on payer {svd.payer_id}.",
                )
            )
        seen_seq.add(svd.sequence)
        total_paid += svd.paid_cents
        total_adj += svd.total_adj_cents

    variance = line.charge_cents - (total_paid + total_adj)
    if variance != 0:
        abs_var = abs(variance)
        code = ERR_LINE_BALANCE if abs_var > rounding_tolerance_cents else ERR_ROUNDING_EXCEEDED
        if rounding_tolerance_cents > 0 and abs_var <= rounding_tolerance_cents:
            # Within allowed rounding tolerance; do not emit violation.
            return violations
        violations.append(
            InvariantViolation(
                code=code,
                claim_id=claim_id,
                line_id=line.line_id,
                variance_cents=variance,
                message=(
                    f"Line {line.line_id}: charge={line.charge_cents} != "
                    f"paid({total_paid}) + adj({total_adj}) [var={variance}]."
                ),
            )
        )
    return violations


def reconcile_claim(claim: ClaimFixture, rounding_tolerance_cents: int = 0) -> List[InvariantViolation]:
    """Verify both line-level and claim-level COB zero-balance invariants."""
    violations: List[InvariantViolation] = []
    line_charge_sum = 0
    claim_paid_sum = 0
    claim_adj_sum = 0

    for line in claim.lines:
        line_charge_sum += line.charge_cents
        violations.extend(reconcile_line(claim.claim_id, line, rounding_tolerance_cents))
        for svd in line.svd_segments:
            claim_paid_sum += svd.paid_cents
            claim_adj_sum += svd.total_adj_cents

    claim_variance = claim.total_charge_cents - (claim_paid_sum + claim_adj_sum)
    if line_charge_sum != claim.total_charge_cents or abs(claim_variance) > rounding_tolerance_cents:
        violations.append(
            InvariantViolation(
                code=ERR_CLAIM_BALANCE,
                claim_id=claim.claim_id,
                line_id=None,
                variance_cents=claim_variance,
                message=(
                    f"Claim {claim.claim_id}: header_charge={claim.total_charge_cents}, "
                    f"sum_lines={line_charge_sum}, paid+adj={claim_paid_sum + claim_adj_sum} "
                    f"[var={claim_variance}]."
                ),
            )
        )
    return violations
