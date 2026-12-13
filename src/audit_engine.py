#!/usr/bin/env python3
"""Deterministic statutory and pricing audit rules for Keystone Health claims.

Implements four primary rules over validated claim records:

* ``PA_SOL_4YR`` -- 42 Pa.C.S. § 5525(a) four-year limitations check with
  leap-day date clamping.
* ``NSA_SURPRISE_BILL`` -- 42 U.S.C. § 300gg-111 / 45 CFR Part 149
  out-of-network emergency or in-network-facility cost-sharing exposure.
* ``IRC_501R_ECA`` -- 26 U.S.C. § 501(r)(6) extraordinary collection action
  before a completed financial-assistance determination.
* ``MPFS_FMV_VARIANCE`` -- billed amount against a GPCI-adjusted MPFS fair
  market value (<15% pass, 15%-40% potential audit, >40% or >=3.0x critical).

The default engine also registers the PA SB 1071 outpatient coinsurance and
CMS NCCI PTP rules from :mod:`src.sb1071_ncci_rules`.

All money is ``Decimal`` quantized to cents with ``ROUND_HALF_UP``; no binary
floating point is used for amounts.  Pricing variance is reported separately
from statutory findings: a statutory violation sets ``FLAGGED`` rather than
being conflated with a pricing tier.

The PY2027 PA GPCI multipliers are configuration inputs.  Replace them with
the current CMS GPCI file before relying on them for a production audit.

This module is technical tooling, not legal advice.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from src.audit_types import (
    PA_PY2027_GPCI_MULTIPLIERS,
    PRICE_VARIANCE_RATIO,
    SOL_YEARS,
    TWO_PLACES,
    AuditResult,
    AuditRule,
    AuditViolation,
    ClaimRecord,
    ClaimStatus,
    CollectorType,
    NetworkStatus,
    add_years_clamped,
    calculate_fmv,
    get_pa_py2027_multiplier,
    money,
)
from src.sb1071_ncci_rules import (
    DEFAULT_PA_SB1071_MAX_COINSURANCE,
    NCCIPEPEdit,
    NCCIPTPModifierRule,
    PASB1071OutpatientCoinsuranceRule,
)

__all__ = [
    "PA_PY2027_GPCI_MULTIPLIERS",
    "PRICE_VARIANCE_RATIO",
    "SOL_YEARS",
    "TWO_PLACES",
    "AuditEngine",
    "AuditResult",
    "AuditRule",
    "AuditViolation",
    "ClaimRecord",
    "ClaimStatus",
    "CollectorType",
    "MPFSHeuristicRule",
    "NetworkStatus",
    "NonProfit501rRule",
    "NSACostSharingRule",
    "PASOLRule",
    "add_years_clamped",
    "calculate_fmv",
    "get_pa_py2027_multiplier",
    "money",
]


class PASOLRule:
    """Enforces the 4-year statute of limitations under 42 Pa.C.S. § 5525(a)."""

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        deadline = add_years_clamped(record.service_date, SOL_YEARS)
        if record.audit_date > deadline:
            return AuditViolation(
                rule_id="PA_SOL_4YR",
                citation="42 Pa.C.S. § 5525(a)",
                severity="HIGH",
                message=(
                    f"Service date {record.service_date.isoformat()} exceeds 4-year "
                    f"window (deadline {deadline.isoformat()}) as of "
                    f"{record.audit_date.isoformat()}."
                ),
            )
        return None


class NSACostSharingRule:
    """Flags balance-billing / cost-sharing exposure under 42 U.S.C. § 300gg-111."""

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        if record.network_status != NetworkStatus.OUT_OF_NETWORK:
            return None
        surprise_context = record.is_emergency_service or record.at_in_network_facility
        excess_charge = record.billed_amount > fmv_amount
        if surprise_context and excess_charge:
            return AuditViolation(
                rule_id="NSA_SURPRISE_BILL",
                citation="42 U.S.C. § 300gg-111 / 45 CFR § 149",
                severity="CRITICAL",
                message=(
                    f"Out-of-network charge ({money(record.billed_amount)}) exceeds FMV "
                    f"({fmv_amount}) in protected emergency/in-network-facility context."
                ),
            )
        return None


class NonProfit501rRule:
    """Flags ECA on nonprofit hospital debt under 26 U.S.C. § 501(r)(6)."""

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        if (
            record.is_nonprofit_hospital
            and record.eca_initiated
            and not record.fap_determination_complete
        ):
            return AuditViolation(
                rule_id="IRC_501R_ECA",
                citation="26 U.S.C. § 501(r)(6)",
                severity="CRITICAL",
                message=(
                    "Extraordinary collection action initiated on nonprofit hospital "
                    "account prior to completed financial assistance determination."
                ),
            )
        return None


class MPFSHeuristicRule:
    """Evaluates billed amount against GPCI-adjusted MPFS fair market value."""

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        if fmv_amount <= Decimal("0.00"):
            return None
        ratio = (Decimal(record.billed_amount) / fmv_amount).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        variance_pct = ((ratio - Decimal("1.0000")) * Decimal("100")).quantize(
            TWO_PLACES, rounding=ROUND_HALF_UP
        )
        if ratio >= PRICE_VARIANCE_RATIO or variance_pct > Decimal("40.00"):
            return AuditViolation(
                rule_id="MPFS_FMV_VARIANCE",
                citation="PY2027 MPFS / PA GPCI",
                severity="HIGH",
                message=f"Billed-to-FMV variance is {variance_pct}% (ratio {ratio}x).",
            )
        if variance_pct >= Decimal("15.00"):
            return AuditViolation(
                rule_id="MPFS_FMV_VARIANCE",
                citation="PY2027 MPFS / PA GPCI",
                severity="MEDIUM",
                message=f"Billed-to-FMV variance is {variance_pct}% (ratio {ratio}x).",
            )
        return None


class AuditEngine:
    def __init__(
        self,
        rules: list[AuditRule] | None = None,
        ncci_edits: Iterable[NCCIPEPEdit] = (),
        max_coinsurance_rate: Decimal = DEFAULT_PA_SB1071_MAX_COINSURANCE,
        allowed_modifiers: Iterable[str] | None = None,
    ) -> None:
        if rules is not None:
            self.rules: list[AuditRule] = list(rules)
            return
        self.rules = [
            PASOLRule(),
            NSACostSharingRule(),
            NonProfit501rRule(),
            MPFSHeuristicRule(),
            PASB1071OutpatientCoinsuranceRule(
                max_coinsurance_rate=max_coinsurance_rate
            ),
            NCCIPTPModifierRule(
                edits=ncci_edits, allowed_modifiers=allowed_modifiers
            ),
        ]

    def audit(self, record: ClaimRecord) -> AuditResult:
        multiplier = get_pa_py2027_multiplier(record.rating_area)
        fmv = calculate_fmv(record.mpfs_base_rate, multiplier, record.modifier)
        if fmv > Decimal("0.00"):
            ratio = (Decimal(record.billed_amount) / fmv).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )
            variance_pct = ((ratio - Decimal("1.0000")) * Decimal("100")).quantize(
                TWO_PLACES, rounding=ROUND_HALF_UP
            )
        else:
            ratio = Decimal("0.0000")
            variance_pct = Decimal("0.00")

        violations: list[AuditViolation] = []
        for rule in self.rules:
            violation = rule.evaluate(record, fmv)
            if violation is not None:
                violations.append(violation)

        has_statutory = any(
            violation.rule_id != "MPFS_FMV_VARIANCE" for violation in violations
        )
        if has_statutory:
            status = ClaimStatus.FLAGGED
        elif ratio >= PRICE_VARIANCE_RATIO or variance_pct > Decimal("40.00"):
            status = ClaimStatus.CRITICAL_OVERCHARGE
        elif variance_pct >= Decimal("15.00"):
            status = ClaimStatus.POTENTIAL_AUDIT
        else:
            status = ClaimStatus.PASS

        return AuditResult(
            claim_id=record.claim_id,
            status=status,
            fmv_amount=fmv,
            variance_ratio=ratio,
            variance_pct=variance_pct,
            violations=violations,
        )
