"""Decimal-precision forensic billing variance rule handler."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from ..models import AuditFinding, CENT, SanitizedClaim, ZERO, to_decimal
from ..registry import default_registry


@default_registry.register(
    rule_id="billing_variance_decimal",
    category="Forensic Audit Engine and Architecture",
    description="Exact Decimal math verification for billed, allowed/QPA, credited, and duplicate charges",
    order=60,
)
def evaluate_billing_variance(claim: SanitizedClaim, config: dict[str, Any]) -> list[AuditFinding]:
    """Perform exact Decimal billing reconciliation and overcharge detection."""
    var_cfg = config.get("variance_thresholds", {})
    tolerance = to_decimal(var_cfg.get("rounding_tolerance_usd", "0.01"))
    material_usd = to_decimal(var_cfg.get("material_overcharge_usd", "25.00"))
    high_pct = to_decimal(var_cfg.get("high_variance_pct", "10.00"))
    mpfs_multiplier = to_decimal(var_cfg.get("mpfs_markup_multiplier", "3.00"))

    findings: list[AuditFinding] = []
    default_template = "A-1" if claim.debt_holder_type == "third_party_collector" else "A-2"

    # 1. Duplicate / unbundled charges
    if claim.duplicate_or_unbundled_charges > tolerance:
        severity = "high" if claim.duplicate_or_unbundled_charges >= material_usd else "medium"
        findings.append(
            AuditFinding(
                rule_id="variance_duplicate_or_unbundled",
                category="Forensic Billing Variance",
                title="Duplicate or Unbundled CPT/HCPCS Charges Detected",
                citation="CMS NCCI Edits / FCEUA 73 P.S. § 2270.4",
                severity=severity,
                description=(
                    f"Identified ${claim.duplicate_or_unbundled_charges} in duplicate or unbundled "
                    "charges included in the claim total."
                ),
                recommended_action="Demand itemized CPT/HCPCS audit and removal of duplicate/unbundled lines.",
                recommended_template=default_template,
                potential_overcharge=claim.duplicate_or_unbundled_charges,
                evidence={"duplicate_or_unbundled_charges": str(claim.duplicate_or_unbundled_charges)},
            )
        )

    # 2. Ledger arithmetic reconciliation: billed - insurance - payments vs demanded
    if claim.billed_amount > ZERO:
        net_ledger = claim.billed_amount - claim.insurance_paid_amount - claim.payments_credited
        if net_ledger < ZERO:
            net_ledger = ZERO

        ledger_variance = claim.demanded_amount - net_ledger
        if ledger_variance > tolerance:
            pct = (
                ((ledger_variance / net_ledger) * Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
                if net_ledger > ZERO
                else Decimal("100.00")
            )
            severity = "high" if (ledger_variance >= material_usd or pct >= high_pct) else "medium"
            findings.append(
                AuditFinding(
                    rule_id="variance_ledger_mismatch",
                    category="Forensic Billing Variance",
                    title="Demanded Amount Exceeds Billed Minus Payments & Insurance",
                    citation="Decimal Ledger Reconciliation",
                    severity=severity,
                    description=(
                        f"Billed (${claim.billed_amount}) minus insurance (${claim.insurance_paid_amount}) "
                        f"and payments (${claim.payments_credited}) equals ${net_ledger}, but demanded "
                        f"amount is ${claim.demanded_amount} (unexplained variance: ${ledger_variance}, {pct}%)."
                    ),
                    recommended_action="Demand full payment ledger and EOB reconciliation.",
                    recommended_template=default_template,
                    potential_overcharge=ledger_variance,
                    evidence={
                        "net_ledger_balance": str(net_ledger),
                        "demanded_amount": str(claim.demanded_amount),
                        "variance_usd": str(ledger_variance),
                        "variance_pct": str(pct),
                    },
                )
            )

    # 3. Allowed / QPA reconciliation for in-network providers
    if claim.allowed_or_qpa_amount > ZERO and claim.provider_network_status == "in_network":
        allowed_patient_cap = (
            claim.allowed_or_qpa_amount - claim.insurance_paid_amount - claim.payments_credited
        )
        if allowed_patient_cap < ZERO:
            allowed_patient_cap = ZERO

        excess_above_allowed = claim.demanded_amount - allowed_patient_cap
        if excess_above_allowed > tolerance:
            severity = "high" if excess_above_allowed >= material_usd else "medium"
            findings.append(
                AuditFinding(
                    rule_id="variance_in_network_writeoff_omitted",
                    category="Forensic Billing Variance",
                    title="In-Network Contractual Write-Off Not Applied",
                    citation="Provider Network Agreement / EOB Allowed Amount",
                    severity=severity,
                    description=(
                        f"In-network allowed amount (${claim.allowed_or_qpa_amount}) minus insurance "
                        f"(${claim.insurance_paid_amount}) and payments (${claim.payments_credited}) leaves "
                        f"${allowed_patient_cap} patient share, but ${claim.demanded_amount} is demanded "
                        f"(excess: ${excess_above_allowed})."
                    ),
                    recommended_action="Dispute missing contractual adjustment using EOB and Template A-2/A-1.",
                    recommended_template=default_template,
                    potential_overcharge=excess_above_allowed,
                    evidence={
                        "allowed_amount": str(claim.allowed_or_qpa_amount),
                        "expected_patient_share": str(allowed_patient_cap),
                        "excess_demanded": str(excess_above_allowed),
                    },
                )
            )

    # 4. MPFS (Medicare Physician Fee Schedule) pricing heuristic & 3-tier variance
    if claim.mpfs_benchmark_amount > ZERO and claim.billed_amount > ZERO:
        variance_pct = (
            ((claim.billed_amount - claim.mpfs_benchmark_amount) / claim.mpfs_benchmark_amount)
            * Decimal("100")
        ).quantize(CENT, rounding=ROUND_HALF_UP)
        excess_over_mpfs = (claim.billed_amount - claim.mpfs_benchmark_amount).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

        if variance_pct > Decimal("40.00") and excess_over_mpfs > ZERO:
            findings.append(
                AuditFinding(
                    rule_id="variance_mpfs_critical_overcharge",
                    category="Forensic Billing Variance",
                    title="MPFS Variance Tier: Critical Overcharge (>40% Above MPFS)",
                    citation="CMS Medicare Physician Fee Schedule (MPFS) Benchmark",
                    severity="high",
                    description=(
                        f"Billed charges (${claim.billed_amount}) exceed MPFS benchmark "
                        f"(${claim.mpfs_benchmark_amount}) by {variance_pct}% (>40% Critical Overcharge tier)."
                    ),
                    recommended_action="Demand itemized CPT justification and challenge above-benchmark markup.",
                    recommended_template=default_template,
                    potential_overcharge=excess_over_mpfs,
                    evidence={
                        "mpfs_benchmark_amount": str(claim.mpfs_benchmark_amount),
                        "variance_pct": str(variance_pct),
                        "mpfs_tier": "Critical Overcharge",
                    },
                )
            )
        elif Decimal("15.00") <= variance_pct <= Decimal("40.00") and excess_over_mpfs > ZERO:
            findings.append(
                AuditFinding(
                    rule_id="variance_mpfs_potential_audit",
                    category="Forensic Billing Variance",
                    title="MPFS Variance Tier: Potential Audit (15%–40% Above MPFS)",
                    citation="CMS Medicare Physician Fee Schedule (MPFS) Benchmark",
                    severity="medium",
                    description=(
                        f"Billed charges (${claim.billed_amount}) exceed MPFS benchmark "
                        f"(${claim.mpfs_benchmark_amount}) by {variance_pct}% (15%–40% Potential Audit tier)."
                    ),
                    recommended_action="Review EOB allowed amount and request itemized billing verification.",
                    recommended_template=default_template,
                    potential_overcharge=excess_over_mpfs,
                    evidence={
                        "mpfs_benchmark_amount": str(claim.mpfs_benchmark_amount),
                        "variance_pct": str(variance_pct),
                        "mpfs_tier": "Potential Audit",
                    },
                )
            )

        mpfs_cap = (claim.mpfs_benchmark_amount * mpfs_multiplier).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        if claim.billed_amount > mpfs_cap:
            markup_ratio = (claim.billed_amount / claim.mpfs_benchmark_amount).quantize(
                CENT, rounding=ROUND_HALF_UP
            )
            findings.append(
                AuditFinding(
                    rule_id="variance_mpfs_markup_outlier",
                    category="Forensic Billing Variance",
                    title="Billed Charges Exceed MPFS 3x Markup Threshold",
                    citation="CMS Medicare Physician Fee Schedule (MPFS) Benchmark",
                    severity="medium",
                    description=(
                        f"Billed charges (${claim.billed_amount}) are {markup_ratio}x the MPFS "
                        f"benchmark (${claim.mpfs_benchmark_amount}), exceeding the {mpfs_multiplier}x "
                        f"threshold (${mpfs_cap})."
                    ),
                    recommended_action=(
                        "Challenge chargemaster markup using MPFS reference pricing and demand "
                        "an itemized CPT/HCPCS justification."
                    ),
                    recommended_template=default_template,
                    potential_overcharge=excess_over_mpfs,
                    evidence={
                        "mpfs_benchmark_amount": str(claim.mpfs_benchmark_amount),
                        "markup_ratio": str(markup_ratio),
                        "threshold_multiplier": str(mpfs_multiplier),
                    },
                )
            )

    return findings
