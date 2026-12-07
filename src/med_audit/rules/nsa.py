"""No Surprises Act balance billing, Notice & Consent, and Federal IDR rule handler."""

from __future__ import annotations

from typing import Any

from ..models import (
    AuditFinding,
    SanitizedClaim,
    ZERO,
    add_business_days,
    count_business_days,
)
from ..registry import default_registry


NSA_PROTECTED_CATEGORIES = {
    "emergency",
    "post_stabilization",
    "ancillary",
    "air_ambulance",
}


@default_registry.register(
    rule_id="no_surprises_act",
    category="No Surprises Act and Billing Rules",
    description="Balance billing prohibitions, Notice & Consent exceptions, QPA disclosure, and Federal IDR rules",
    order=50,
)
def evaluate_nsa(claim: SanitizedClaim, config: dict[str, Any]) -> list[AuditFinding]:
    """Evaluate Federal No Surprises Act billing protections and IDR rules."""
    nsa_cfg = config.get("statutory_limits", {}).get("no_surprises_act", {})
    open_neg_bdays = int(nsa_cfg.get("open_negotiation_business_days", 30))
    idr_init_bdays = int(nsa_cfg.get("idr_initiation_business_days", 4))
    max_batch = int(nsa_cfg.get("idr_max_batch_items", 50))
    top_langs = int(nsa_cfg.get("top_state_languages_required", 15))
    standard_hours = int(nsa_cfg.get("standard_consent_hours", 72))
    same_day_hours = int(nsa_cfg.get("same_day_consent_hours", 3))

    findings: list[AuditFinding] = []
    is_oon = claim.provider_network_status == "out_of_network"
    in_net_facility = claim.facility_network_status == "in_network"
    cat = claim.service_category

    # Determine whether claim falls within NSA scope
    nsa_applicable = is_oon and (
        cat in NSA_PROTECTED_CATEGORIES or (cat == "non_emergency" and in_net_facility)
    )

    if not nsa_applicable and claim.idr_batch_line_item_count <= max_batch:
        return findings

    # 1. Balance Billing Prohibitions & Notice/Consent Exceptions
    balance_billing_prohibited = False
    waiver_invalid_reasons: list[str] = []

    if is_oon and cat == "emergency":
        balance_billing_prohibited = True
    elif is_oon and cat == "air_ambulance":
        balance_billing_prohibited = True
    elif is_oon and cat == "ancillary" and in_net_facility:
        balance_billing_prohibited = True
        if claim.notice_and_consent_signed:
            waiver_invalid_reasons.append(
                "Ancillary specialists at in-network facilities cannot obtain a valid NSA balance-billing waiver"
            )
    elif is_oon and (cat == "post_stabilization" or (cat == "non_emergency" and in_net_facility)):
        if not claim.notice_and_consent_signed:
            balance_billing_prohibited = True
            waiver_invalid_reasons.append("No signed written Notice & Consent waiver on file")
        else:
            if not claim.notice_and_consent_voluntary:
                waiver_invalid_reasons.append("Consent was not obtained voluntarily")
            required_hours = same_day_hours if cat == "post_stabilization" else standard_hours
            if claim.notice_and_consent_hours_prior < required_hours:
                waiver_invalid_reasons.append(
                    f"Notice provided {claim.notice_and_consent_hours_prior}h prior (requires >= {required_hours}h)"
                )
            if not claim.notice_language_top_15_available:
                waiver_invalid_reasons.append(
                    f"Notice & Consent not available in the top {top_langs} state languages"
                )
            if waiver_invalid_reasons:
                balance_billing_prohibited = True

    if waiver_invalid_reasons:
        findings.append(
            AuditFinding(
                rule_id="nsa_invalid_notice_and_consent",
                category="No Surprises Act",
                title="Invalid or Missing Notice & Consent Balance Billing Waiver",
                citation="42 U.S.C. § 300gg-111(b) & 45 C.F.R. § 149.420",
                severity="high",
                description="; ".join(waiver_invalid_reasons) + ".",
                recommended_action="Assert NSA protection and dispute balance bill using Template C.",
                recommended_template="C",
                evidence={"reasons": waiver_invalid_reasons, "service_category": cat},
            )
        )

    if balance_billing_prohibited:
        overcharge = ZERO
        if claim.in_network_cost_share > ZERO and claim.demanded_amount > claim.in_network_cost_share:
            overcharge = claim.demanded_amount - claim.in_network_cost_share
        elif claim.in_network_cost_share == ZERO and claim.demanded_amount > ZERO:
            # Flag full demanded balance if cost-share not yet reduced to in-network level
            overcharge = claim.demanded_amount

        if overcharge > ZERO or claim.demanded_amount > claim.in_network_cost_share:
            cat_labels = {
                "emergency": "Out-of-network emergency services",
                "ancillary": "Out-of-network ancillary provider at an in-network facility",
                "air_ambulance": "Out-of-network air ambulance services",
                "post_stabilization": "Post-stabilization services without valid waiver",
                "non_emergency": "Out-of-network non-emergency services at in-network facility without valid waiver",
            }
            findings.append(
                AuditFinding(
                    rule_id="nsa_prohibited_balance_billing",
                    category="No Surprises Act",
                    title=f"Prohibited NSA Balance Billing ({cat_labels.get(cat, cat)})",
                    citation="42 U.S.C. § 300gg-111 / § 300gg-131 / § 300gg-132",
                    severity="critical",
                    description=(
                        f"Patient cannot be balance billed beyond in-network cost-sharing "
                        f"(${claim.in_network_cost_share}). Current demand is ${claim.demanded_amount}, "
                        f"indicating a ${overcharge} potential balance-billing overcharge."
                    ),
                    recommended_action=(
                        "Send Template C No Surprises Act balance billing dispute; provider and payer "
                        "must resolve payment via Open Negotiation / Federal IDR."
                    ),
                    recommended_template="C",
                    potential_overcharge=overcharge,
                    evidence={
                        "service_category": cat,
                        "in_network_cost_share": str(claim.in_network_cost_share),
                        "demanded_amount": str(claim.demanded_amount),
                    },
                )
            )

    # 2. Federal IDR & QPA Disclosure Rules
    if nsa_applicable and (not claim.qpa_disclosed or claim.allowed_or_qpa_amount <= ZERO):
        findings.append(
            AuditFinding(
                rule_id="nsa_qpa_disclosure_missing",
                category="No Surprises Act - Federal IDR",
                title="Missing Qualifying Payment Amount (QPA) Disclosure",
                citation="45 C.F.R. § 149.140(d)",
                severity="medium",
                description=(
                    "Qualifying Payment Amount (QPA) was not disclosed or is $0.00 on an NSA-covered "
                    "out-of-network claim. Payers must disclose the QPA to support cost-sharing and IDR."
                ),
                recommended_action="Demand QPA certification and in-network cost-share calculation via Template C.",
                recommended_template="C",
            )
        )

    if claim.open_negotiation_start_date is not None:
        neg_end = add_business_days(claim.open_negotiation_start_date, open_neg_bdays)
        idr_deadline = add_business_days(neg_end, idr_init_bdays)
        elapsed_bdays = count_business_days(claim.open_negotiation_start_date, claim.audit_date)

        if elapsed_bdays < open_neg_bdays:
            findings.append(
                AuditFinding(
                    rule_id="nsa_idr_open_negotiation_active",
                    category="No Surprises Act - Federal IDR",
                    title="30-Business-Day Federal Open Negotiation Period Active",
                    citation="45 C.F.R. § 149.510(b)(1)",
                    severity="low",
                    description=(
                        f"{elapsed_bdays} of {open_neg_bdays} business days elapsed since open negotiation "
                        f"started ({claim.open_negotiation_start_date.isoformat()}). Window ends {neg_end.isoformat()}; "
                        f"Federal IDR initiation deadline is {idr_deadline.isoformat()}."
                    ),
                    recommended_action="Track payer-provider open negotiation; patient owes only in-network cost-sharing.",
                    recommended_template="C",
                    evidence={
                        "elapsed_business_days": elapsed_bdays,
                        "open_negotiation_end_date": neg_end.isoformat(),
                        "idr_initiation_deadline": idr_deadline.isoformat(),
                    },
                )
            )
        elif claim.audit_date <= idr_deadline:
            findings.append(
                AuditFinding(
                    rule_id="nsa_idr_initiation_window",
                    category="No Surprises Act - Federal IDR",
                    title="4-Business-Day Federal IDR Initiation Window Open",
                    citation="45 C.F.R. § 149.510(b)(2)",
                    severity="medium",
                    description=(
                        f"30-business-day open negotiation ended {neg_end.isoformat()}. "
                        f"Federal IDR portal initiation must occur by {idr_deadline.isoformat()}."
                    ),
                    recommended_action="Ensure provider/payer resolve via Federal IDR without billing the patient.",
                    recommended_template="C",
                    evidence={"idr_initiation_deadline": idr_deadline.isoformat()},
                )
            )

    if claim.idr_batch_line_item_count > max_batch:
        findings.append(
            AuditFinding(
                rule_id="nsa_idr_batch_limit_exceeded",
                category="No Surprises Act - Federal IDR",
                title="Federal IDR Batching Limit Exceeded (>50 Line Items)",
                citation="45 C.F.R. § 149.510(c)(3) / CMS IDR Batching Guidance",
                severity="medium",
                description=(
                    f"Dispute contains {claim.idr_batch_line_item_count} line items, exceeding the "
                    f"maximum batch limit of {max_batch} items per Federal IDR dispute."
                ),
                recommended_action=f"Split batched IDR submission into chunks of <= {max_batch} eligible line items.",
                evidence={
                    "line_item_count": claim.idr_batch_line_item_count,
                    "max_batch_limit": max_batch,
                },
            )
        )

    return findings
