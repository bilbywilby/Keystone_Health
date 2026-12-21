#!/usr/bin/env python3
"""Pure-stdlib subsidy, resilience, and claim-variance math (Decimal).

Provides deterministic helpers for:
- ACA/FPL subsidy cap estimation (household size + income + benchmark premium)
- allowed-amount resilience scoring against a Medicare/benchmark base (heuristic
  score, not a statutory determination)
- billed-vs-FMV claim variance and patient-responsibility excess

All arithmetic uses ``Decimal`` with explicit quantization (no float math).
Inputs are converted via ``Decimal(str(value))``. No network access, no PHI
persistence. Constants (FPL base/step, brackets, thresholds) are reference
inputs; verify against current CMS/IRS/PID guidance before regulated use.

Overlap note: ``audit_claim_variance`` is a pure calculator. The engine's
``MPFSHeuristicRule`` in ``src/audit_engine.py`` applies similar 15%/40%
variance thresholds for ``AuditViolation`` records; keep thresholds aligned if
either side changes.

This module is technical tooling, not legal or tax advice.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

TWO_PLACES = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")

# Reference constants (verify for the applicable plan year).
FPL_2026_BASE = Decimal("15650")
FPL_2026_STEP = Decimal("5500")
CLIFF_THRESHOLD_PCT = Decimal("400")
ARPA_CAP_RATE = Decimal("0.085")

PASS_VARIANCE_PCT = Decimal("15.00")
AUDIT_VARIANCE_PCT = Decimal("40.00")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _q4(value: Decimal) -> Decimal:
    return value.quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)


def _dec(value: Decimal | float | str | int) -> Decimal:
    return Decimal(str(value))


@dataclass(frozen=True)
class SubsidyAuditResult:
    household_size: int
    annual_income: Decimal
    fpl_threshold: Decimal
    fpl_percent: Decimal
    is_above_400_cliff: bool
    applicable_percentage: Decimal
    max_annual_contribution: Decimal
    monthly_capped_premium: Decimal
    monthly_benchmark_premium: Decimal
    monthly_subsidy: Decimal


@dataclass(frozen=True)
class ResilienceAuditResult:
    cpt_code: str
    allowed_amount: Decimal
    medicare_benchmark: Decimal
    adjusted_benchmark: Decimal
    allowed_to_benchmark_ratio: Decimal
    resilience_score: Decimal
    status: str


@dataclass(frozen=True)
class ClaimVarianceResult:
    billed_amount: Decimal
    medicare_base: Decimal
    contract_modifier: Decimal
    fair_market_value: Decimal
    variance_amount: Decimal
    variance_pct: Decimal
    risk_level: str
    expected_patient_resp: Decimal
    actual_patient_resp: Decimal
    balance_billing_excess: Decimal


def fpl_threshold(household_size: int, *, base: Decimal = FPL_2026_BASE, step: Decimal = FPL_2026_STEP) -> Decimal:
    if household_size < 1:
        raise ValueError("household_size must be >= 1")
    return base + (Decimal(household_size - 1) * step)


def fpl_applicable_percentage(fpl_pct: Decimal, *, enhanced_credits_active: bool = False) -> Decimal:
    """Return the applicable contribution percentage for an FPL percent.

    Uses the reference brackets encoded in this module (ported from the
    November 2026 packet). For the post-ARPA/IRA enhanced-credit case, >400% is
    capped at ``ARPA_CAP_RATE``; for the standard case, >400% returns 1.0000
    (subsidy cliff). Verify brackets against the applicable plan-year IRS/CMS
    tables before regulated use.
    """
    pct = _dec(fpl_pct)
    if enhanced_credits_active:
        if pct <= Decimal("150"):
            return Decimal("0.0000")
        if pct <= Decimal("200"):
            return ((pct - Decimal("150")) / Decimal("50")) * Decimal("0.0200")
        if pct <= Decimal("250"):
            return Decimal("0.0200") + ((pct - Decimal("200")) / Decimal("50")) * Decimal("0.0200")
        if pct <= Decimal("300"):
            return Decimal("0.0400") + ((pct - Decimal("250")) / Decimal("50")) * Decimal("0.0200")
        if pct <= Decimal("400"):
            return Decimal("0.0600") + ((pct - Decimal("300")) / Decimal("100")) * Decimal("0.0250")
        return ARPA_CAP_RATE

    # Standard (non-enhanced) reference brackets.
    if pct > CLIFF_THRESHOLD_PCT:
        return Decimal("1.0000")
    if pct <= Decimal("150"):
        return Decimal("0.0200")
    if pct <= Decimal("200"):
        return Decimal("0.0400") + ((pct - Decimal("150")) / Decimal("50")) * Decimal("0.0250")
    if pct <= Decimal("250"):
        return Decimal("0.0650") + ((pct - Decimal("200")) / Decimal("50")) * Decimal("0.0180")
    if pct <= Decimal("300"):
        return Decimal("0.0830") + ((pct - Decimal("250")) / Decimal("50")) * Decimal("0.0150")
    return Decimal("0.0980")


def calculate_fpl_subsidy(
    annual_income: Decimal | float | str | int,
    household_size: int,
    monthly_benchmark_premium: Decimal | float | str | int,
    *,
    enhanced_credits_active: bool = False,
    fpl_base: Decimal = FPL_2026_BASE,
    fpl_step: Decimal = FPL_2026_STEP,
) -> SubsidyAuditResult:
    """Estimate monthly premium subsidy from income, household size, benchmark."""
    if household_size < 1:
        raise ValueError("household_size must be >= 1")
    income = _dec(annual_income)
    benchmark = _dec(monthly_benchmark_premium)
    if income < 0 or benchmark < 0:
        raise ValueError("income and premium must be non-negative")

    threshold = fpl_threshold(household_size, base=fpl_base, step=fpl_step)
    pct = (income / threshold) * Decimal("100")
    above_cliff = pct > CLIFF_THRESHOLD_PCT
    applicable = fpl_applicable_percentage(pct, enhanced_credits_active=enhanced_credits_active)

    if above_cliff and not enhanced_credits_active:
        max_annual = benchmark * Decimal("12")
        monthly_cap = benchmark
        monthly_subsidy = Decimal("0.00")
    else:
        max_annual = income * applicable
        monthly_cap = max_annual / Decimal("12")
        monthly_subsidy = max(Decimal("0.00"), benchmark - monthly_cap)

    return SubsidyAuditResult(
        household_size=household_size,
        annual_income=_q2(income),
        fpl_threshold=_q2(threshold),
        fpl_percent=_q2(pct),
        is_above_400_cliff=above_cliff,
        applicable_percentage=_q4(applicable),
        max_annual_contribution=_q2(max_annual),
        monthly_capped_premium=_q2(monthly_cap),
        monthly_benchmark_premium=_q2(benchmark),
        monthly_subsidy=_q2(monthly_subsidy),
    )


def check_allowed_amount_resilience(
    cpt_code: str,
    allowed_amount: Decimal | float | str | int,
    medicare_benchmark: Decimal | float | str | int,
    geographic_adjustment: Decimal | float | str | int = "1.00",
) -> ResilienceAuditResult:
    """Score an allowed amount against a geographically adjusted benchmark."""
    allowed = _dec(allowed_amount)
    base = _dec(medicare_benchmark)
    geo = _dec(geographic_adjustment)
    if base <= 0 or geo <= 0:
        raise ValueError("medicare_benchmark and geographic_adjustment must be > 0")
    if allowed < 0:
        raise ValueError("allowed_amount must be non-negative")

    adjusted = base * geo
    ratio = allowed / adjusted
    if ratio <= Decimal("1.25"):
        score = Decimal("100.00")
        status = "RESILIENT"
    elif ratio <= Decimal("2.00"):
        score = Decimal("100") - ((ratio - Decimal("1.25")) / Decimal("0.75")) * Decimal("40")
        status = "MODERATE_MARKUP"
    elif ratio < Decimal("3.00"):
        score = Decimal("60") - ((ratio - Decimal("2.00")) / Decimal("1.00")) * Decimal("60")
        status = "HIGH_EXPOSURE"
    else:
        score = Decimal("0.00")
        status = "CRITICAL_EXPOSURE"

    return ResilienceAuditResult(
        cpt_code=str(cpt_code).strip(),
        allowed_amount=_q2(allowed),
        medicare_benchmark=_q2(base),
        adjusted_benchmark=_q2(adjusted),
        allowed_to_benchmark_ratio=_q4(ratio),
        resilience_score=_q2(score),
        status=status,
    )


def audit_claim_variance(
    billed_amount: Decimal | float | str | int,
    medicare_base: Decimal | float | str | int,
    contract_modifier: Decimal | float | str | int = "1.25",
    *,
    allowed_amount: Decimal | float | str | int | None = None,
    plan_paid: Decimal | float | str | int = "0.00",
    coinsurance_rate: Decimal | float | str | int = "0.20",
    remaining_deductible: Decimal | float | str | int = "0.00",
    copay: Decimal | float | str | int = "0.00",
    actual_patient_resp: Decimal | float | str | int | None = None,
) -> ClaimVarianceResult:
    """Compare a billed amount to an FMV baseline and estimate balance-billing excess."""
    billed = _dec(billed_amount)
    base = _dec(medicare_base)
    modifier = _dec(contract_modifier)
    if base <= 0 or modifier <= 0:
        raise ValueError("medicare_base and contract_modifier must be > 0")
    if billed < 0:
        raise ValueError("billed_amount must be non-negative")

    fmv = base * modifier
    variance_amount = billed - fmv
    variance_pct = (variance_amount / fmv) * Decimal("100")

    if variance_pct < PASS_VARIANCE_PCT:
        risk = "PASS"
    elif variance_pct <= AUDIT_VARIANCE_PCT:
        risk = "POTENTIAL_AUDIT"
    else:
        risk = "CRITICAL_OVERCHARGE"

    allowed = _dec(allowed_amount) if allowed_amount is not None else fmv
    paid = _dec(plan_paid)
    coinsurance = _dec(coinsurance_rate)
    deductible_remaining = _dec(remaining_deductible)
    copay_amount = _dec(copay)

    deductible_applied = min(allowed, deductible_remaining)
    post_deductible = max(Decimal("0.00"), allowed - deductible_applied)
    expected_resp = deductible_applied + (post_deductible * coinsurance) + copay_amount
    actual_resp = (
        _dec(actual_patient_resp)
        if actual_patient_resp is not None
        else max(Decimal("0.00"), billed - paid)
    )
    balance_excess = max(Decimal("0.00"), actual_resp - expected_resp)

    return ClaimVarianceResult(
        billed_amount=_q2(billed),
        medicare_base=_q2(base),
        contract_modifier=_q4(modifier),
        fair_market_value=_q2(fmv),
        variance_amount=_q2(variance_amount),
        variance_pct=_q2(variance_pct),
        risk_level=risk,
        expected_patient_resp=_q2(expected_resp),
        actual_patient_resp=_q2(actual_resp),
        balance_billing_excess=_q2(balance_excess),
    )


def serialize_result(obj: Any) -> Any:
    """Convert dataclasses/Decimals into JSON-safe primitives (Decimals as strings)."""
    if hasattr(obj, "__dataclass_fields__"):
        return serialize_result(asdict(obj))
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, dict):
        return {k: serialize_result(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [serialize_result(v) for v in obj]
    return obj


def build_advocacy_forensic_summary(
    *,
    fpl_base: Decimal = FPL_2026_BASE,
    fpl_step: Decimal = FPL_2026_STEP,
) -> dict[str, Any]:
    """Build the reference forensic-summary payload (pure, no file I/O).

    This mirrors the original November-packet ``build_advocacy_forensic_summary``
    shape but does not write to disk. Callers that need to persist the result
    should write atomically with explicit permissions.
    """
    hh2_400 = fpl_base + fpl_step
    sample_income = (hh2_400 * Decimal("4.10")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return {
        "schema_version": "1.0",
        "fpl_subsidy_examples": {
            "hh1_200pct_standard": serialize_result(
                asdict(calculate_fpl_subsidy(fpl_base * Decimal("2"), 1, "650.00", enhanced_credits_active=False))
            ),
            "hh2_410pct_standard_cliff": serialize_result(
                asdict(calculate_fpl_subsidy(sample_income, 2, "1200.00", enhanced_credits_active=False))
            ),
            "hh2_410pct_enhanced_cap": serialize_result(
                asdict(calculate_fpl_subsidy(sample_income, 2, "1200.00", enhanced_credits_active=True))
            ),
        },
        "resilience_examples": {
            "cpt_99214_moderate": serialize_result(
                asdict(check_allowed_amount_resilience("99214", "210.00", "125.00", "1.00"))
            ),
            "cpt_72148_critical": serialize_result(
                asdict(check_allowed_amount_resilience("72148", "1200.00", "350.00", "1.00"))
            ),
        },
        "claim_variance_examples": {
            "within_threshold": serialize_result(
                asdict(
                    audit_claim_variance(
                        "140.00",
                        "100.00",
                        "1.25",
                        allowed_amount="125.00",
                        plan_paid="100.00",
                        coinsurance_rate="0.20",
                        actual_patient_resp="25.00",
                    )
                )
            ),
            "overcharge_with_balance_bill": serialize_result(
                asdict(
                    audit_claim_variance(
                        "450.00",
                        "100.00",
                        "1.25",
                        allowed_amount="125.00",
                        plan_paid="100.00",
                        coinsurance_rate="0.20",
                        actual_patient_resp="350.00",
                    )
                )
            ),
        },
    }


__all__ = [
    "ARPA_CAP_RATE",
    "AUDIT_VARIANCE_PCT",
    "CLIFF_THRESHOLD_PCT",
    "ClaimVarianceResult",
    "FPL_2026_BASE",
    "FPL_2026_STEP",
    "PASS_VARIANCE_PCT",
    "ResilienceAuditResult",
    "SubsidyAuditResult",
    "audit_claim_variance",
    "build_advocacy_forensic_summary",
    "calculate_fpl_subsidy",
    "check_allowed_amount_resilience",
    "fpl_applicable_percentage",
    "fpl_threshold",
    "serialize_result",
]
