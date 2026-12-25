"""Pennsylvania FCEUA compliance rule handler (73 P.S. § 2270.4)."""

from __future__ import annotations

from typing import Any

from ..models import AuditFinding, SanitizedClaim, ZERO
from ..registry import default_registry


@default_registry.register(
    rule_id="pa_fceua_compliance",
    category="Statutory Compliance and Legal Framework",
    description="Pennsylvania Fair Credit Extension Uniformity Act first-party and collector protections",
    order=20,
)
def evaluate_fceua(claim: SanitizedClaim, config: dict[str, Any]) -> list[AuditFinding]:
    """Evaluate Pennsylvania FCEUA rules for first-party providers and collectors."""
    if claim.state != "PA":
        return []

    citation = config.get("statutory_limits", {}).get("fceua", {}).get(
        "statute_citation", "73 P.S. § 2270.4"
    )
    findings: list[AuditFinding] = []

    if claim.threatened_arrest_or_unlawful_action:
        findings.append(
            AuditFinding(
                rule_id="fceua_unlawful_threats",
                category="PA FCEUA",
                title="Prohibited Threats of Arrest or Unlawful Action",
                citation=f"{citation}(b)",
                severity="critical",
                description=(
                    "Entity threatened arrest, criminal prosecution, or unlawful action to collect "
                    "a civil medical debt in violation of Pennsylvania FCEUA."
                ),
                recommended_action=(
                    "Preserve communication logs, report to PA Attorney General Bureau of Consumer "
                    "Protection, and issue formal written dispute."
                ),
                recommended_template=(
                    "A-2" if claim.debt_holder_type == "first_party_provider" else "A-1"
                ),
            )
        )

    if claim.debt_holder_type == "first_party_provider":
        # First-party provider billing dispute protections under FCEUA
        has_billing_issue = (
            claim.false_or_misleading_representation
            or claim.duplicate_or_unbundled_charges > ZERO
            or claim.demanded_amount > ZERO
        )
        if claim.false_or_misleading_representation:
            findings.append(
                AuditFinding(
                    rule_id="fceua_first_party_misrepresentation",
                    category="PA FCEUA",
                    title="First-Party Provider Unfair or Deceptive Billing Representation",
                    citation=citation,
                    severity="high",
                    description=(
                        "Pennsylvania FCEUA directly prohibits first-party healthcare creditors from "
                        "misrepresenting the amount, status, or legal enforceability of a debt."
                    ),
                    recommended_action="Send Template A-2 FCEUA itemized billing inquiry and dispute.",
                    recommended_template="A-2",
                )
            )
        elif has_billing_issue and claim.written_dispute_sent_date is None:
            findings.append(
                AuditFinding(
                    rule_id="fceua_first_party_itemization_right",
                    category="PA FCEUA",
                    title="First-Party Provider Billing Dispute & Itemization Protection",
                    citation=citation,
                    severity="low",
                    description=(
                        "First-party healthcare providers in Pennsylvania are subject to FCEUA unfair "
                        "and deceptive act prohibitions; an itemized CPT/HCPCS billing audit should be requested."
                    ),
                    recommended_action="Send Template A-2 itemized billing inquiry to the provider billing office.",
                    recommended_template="A-2",
                )
            )

    return findings
