"""Pennsylvania Statute of Limitations & Regulation F time-barred debt rules."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from ..models import AuditFinding, SanitizedClaim, add_years_safe
from ..registry import default_registry


@default_registry.register(
    rule_id="pa_statute_of_limitations",
    category="Statutory Compliance and Legal Framework",
    description="4-year PA contract SOL (42 Pa.C.S. § 5525(a)) and Reg F time-barred suit prohibition",
    order=30,
)
def evaluate_pa_sol(claim: SanitizedClaim, config: dict[str, Any]) -> list[AuditFinding]:
    """Check whether a PA medical debt is time-barred under 42 Pa.C.S. § 5525(a)."""
    if claim.state != "PA":
        return []

    sol_cfg = config.get("statutory_limits", {}).get("pa_sol", {})
    sol_years = int(sol_cfg.get("contract_years", 4))
    citation = sol_cfg.get("statute_citation", "42 Pa.C.S. § 5525(a)")

    accrual_date = claim.last_payment_or_default_date or claim.date_of_service
    if accrual_date is None:
        return []

    sol_expiry = add_years_safe(accrual_date, sol_years)
    if claim.sol_tolling_days > 0:
        sol_expiry = sol_expiry + timedelta(days=claim.sol_tolling_days)
    is_time_barred = claim.audit_date > sol_expiry
    findings: list[AuditFinding] = []

    if claim.post_default_payment_or_ack:
        findings.append(
            AuditFinding(
                rule_id="SOL_MANUAL_REVIEW_PAYMENT_ACK",
                category="PA Statute of Limitations",
                title="Post-Default Payment or Written Acknowledgment Flagged for SOL Review",
                citation=citation,
                severity="medium",
                description=(
                    "A post-default payment or written acknowledgment was flagged. Under Pennsylvania law, "
                    "fact-specific legal review is required to determine whether tolling or revival applies "
                    "rather than mechanically resetting the 4-year limitation date."
                ),
                recommended_action="Consult legal counsel before making any further payment or acknowledgment.",
                evidence={
                    "accrual_date": accrual_date.isoformat(),
                    "sol_tolling_days": claim.sol_tolling_days,
                },
            )
        )

    if is_time_barred:
        days_past = (claim.audit_date - sol_expiry).days
        findings.append(
            AuditFinding(
                rule_id="pa_sol_time_barred_debt",
                category="PA Statute of Limitations",
                title="Time-Barred Medical Debt (Affirmative Defense Available)",
                citation=citation,
                severity="high",
                description=(
                    f"Accrual date ({accrual_date.isoformat()}) is {days_past} days past the "
                    f"{sol_years}-year Pennsylvania contract limitation cutoff ({sol_expiry.isoformat()}). "
                    "Do not make a partial payment or written acknowledgment that could risk restarting the clock."
                ),
                recommended_action=(
                    "Issue Template B time-barred debt cease-and-desist notice; assert 42 Pa.C.S. § 5525(a) "
                    "as an affirmative defense if sued."
                ),
                recommended_template="B",
                evidence={
                    "accrual_date": accrual_date.isoformat(),
                    "sol_expiration_date": sol_expiry.isoformat(),
                    "days_past_expiration": days_past,
                },
            )
        )

        if claim.threatened_lawsuit_on_time_barred:
            findings.append(
                AuditFinding(
                    rule_id="reg_f_time_barred_lawsuit_threat",
                    category="Regulation F / FDCPA",
                    title="Prohibited Lawsuit or Threat of Litigation on Time-Barred Debt",
                    citation="12 C.F.R. § 1006.26(b) & 15 U.S.C. § 1692e",
                    severity="critical",
                    description=(
                        "Collector threatened or filed a lawsuit on a debt past the 4-year "
                        "Pennsylvania statute of limitations, strictly prohibited under Regulation F."
                    ),
                    recommended_action=(
                        "Immediately send Template B cease-and-desist letter and document threat for "
                        "CFPB/PA AG enforcement and FDCPA statutory damages."
                    ),
                    recommended_template="B",
                    evidence={"sol_expiration_date": sol_expiry.isoformat()},
                )
            )
    elif claim.threatened_lawsuit_on_time_barred:
        findings.append(
            AuditFinding(
                rule_id="reg_f_unverified_suit_threat",
                category="Regulation F / FDCPA",
                title="Flagged Lawsuit Threat Requires Accrual Verification",
                citation="12 C.F.R. § 1006.26(b)",
                severity="medium",
                description=(
                    "A lawsuit threat was flagged, though calculated accrual date is within 4 years. "
                    "Verify the exact date of default and original contract accrual."
                ),
                recommended_action="Verify payment history and request itemized verification.",
                recommended_template="A-1" if claim.debt_holder_type == "third_party_collector" else "A-2",
            )
        )

    return findings
