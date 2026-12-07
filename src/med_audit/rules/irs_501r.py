"""IRS Section 501(r) tax-exempt hospital billing & ECA moratorium rules."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from ..models import AuditFinding, SanitizedClaim, ZERO
from ..registry import default_registry


@default_registry.register(
    rule_id="irs_501r_compliance",
    category="Statutory Compliance and Legal Framework",
    description="IRC § 501(r) 120-day ECA moratorium, 240-day FAP window, and AGB limitation checks",
    order=40,
)
def evaluate_irs_501r(claim: SanitizedClaim, config: dict[str, Any]) -> list[AuditFinding]:
    """Evaluate IRS Section 501(r) rules for tax-exempt 501(c)(3) hospitals."""
    if not claim.hospital_tax_exempt_501c3:
        return []

    cfg = config.get("statutory_limits", {}).get("irs_501r", {})
    eca_days = int(cfg.get("eca_moratorium_days", 120))
    fap_days = int(cfg.get("fap_application_window_days", 240))
    prior_notice_days = int(cfg.get("eca_prior_notice_days", 30))

    findings: list[AuditFinding] = []
    first_bill = claim.first_discharge_bill_date

    # 1. 120-day ECA Moratorium check
    if claim.eca_initiated and first_bill is not None:
        eca_date = claim.eca_initiated_date or claim.audit_date
        moratorium_end = first_bill + timedelta(days=eca_days)
        days_since_bill = (eca_date - first_bill).days
        if days_since_bill < eca_days:
            findings.append(
                AuditFinding(
                    rule_id="irs_501r_eca_moratorium_violation",
                    category="IRS Section 501(r)",
                    title="Premature Extraordinary Collection Action (120-Day Moratorium Violation)",
                    citation="26 U.S.C. § 501(r)(6); 26 C.F.R. § 1.501(r)-6(c)",
                    severity="critical",
                    description=(
                        f"Tax-exempt hospital initiated ECA only {days_since_bill} days after the first "
                        f"post-discharge bill ({first_bill.isoformat()}), violating the {eca_days}-day "
                        f"notification moratorium (earliest allowed: {moratorium_end.isoformat()})."
                    ),
                    recommended_action="Send Template D IRC § 501(r) moratorium & financial assistance demand.",
                    recommended_template="D",
                    evidence={
                        "first_discharge_bill_date": first_bill.isoformat(),
                        "eca_date": eca_date.isoformat(),
                        "days_elapsed": days_since_bill,
                        "moratorium_end_date": moratorium_end.isoformat(),
                    },
                )
            )

        if claim.eca_prior_notice_date is None:
            findings.append(
                AuditFinding(
                    rule_id="irs_501r_missing_30day_eca_notice",
                    category="IRS Section 501(r)",
                    title="Missing 30-Day Prior Written Notice Before ECA",
                    citation="26 C.F.R. § 1.501(r)-6(c)(4)",
                    severity="high",
                    description=(
                        f"Tax-exempt hospital initiated ECA without documented {prior_notice_days}-day "
                        "prior written notice enclosing the plain-language FAP summary."
                    ),
                    recommended_action="Demand immediate ECA suspension via Template D.",
                    recommended_template="D",
                )
            )
        else:
            notice_lead = (eca_date - claim.eca_prior_notice_date).days
            if notice_lead < prior_notice_days:
                findings.append(
                    AuditFinding(
                        rule_id="irs_501r_insufficient_30day_eca_notice",
                        category="IRS Section 501(r)",
                        title="Insufficient 30-Day Prior Notice Lead Time Before ECA",
                        citation="26 C.F.R. § 1.501(r)-6(c)(4)",
                        severity="high",
                        description=(
                            f"Prior written ECA notice was sent only {notice_lead} days before ECA, "
                            f"short of the required {prior_notice_days} days."
                        ),
                        recommended_action="Send Template D demanding ECA withdrawal.",
                        recommended_template="D",
                        evidence={"notice_lead_days": notice_lead},
                    )
                )

    # 2. 240-day FAP Application Window
    if first_bill is not None:
        fap_deadline = first_bill + timedelta(days=fap_days)
        days_since_first_bill = (claim.audit_date - first_bill).days

        if claim.fap_application_date is not None:
            app_elapsed = (claim.fap_application_date - first_bill).days
            if app_elapsed <= fap_days and claim.eca_initiated:
                findings.append(
                    AuditFinding(
                        rule_id="irs_501r_eca_during_fap_review",
                        category="IRS Section 501(r)",
                        title="ECA Active Despite Timely FAP Application Within 240-Day Window",
                        citation="26 C.F.R. § 1.501(r)-6(c)(5)",
                        severity="critical",
                        description=(
                            f"FAP application was submitted {app_elapsed} days after first discharge bill "
                            f"(within {fap_days}-day window), requiring mandatory suspension of all ECAs."
                        ),
                        recommended_action="Serve Template D demanding immediate suspension of ECAs pending FAP determination.",
                        recommended_template="D",
                        evidence={
                            "fap_application_date": claim.fap_application_date.isoformat(),
                            "fap_window_deadline": fap_deadline.isoformat(),
                        },
                    )
                )
        elif days_since_first_bill <= fap_days:
            days_left = fap_days - days_since_first_bill
            findings.append(
                AuditFinding(
                    rule_id="irs_501r_active_fap_window",
                    category="IRS Section 501(r)",
                    title="240-Day Financial Assistance Policy (FAP) Window Still Open",
                    citation="26 C.F.R. § 1.501(r)-6(b)-(c)",
                    severity="low",
                    description=(
                        f"{days_left} days remain in the {fap_days}-day FAP application window "
                        f"(deadline: {fap_deadline.isoformat()}). Submitting a FAP application suspends ECAs."
                    ),
                    recommended_action="Submit FAP application and send Template D moratorium notice.",
                    recommended_template="D",
                    evidence={
                        "days_remaining": days_left,
                        "fap_window_deadline": fap_deadline.isoformat(),
                    },
                )
            )

    # 3. Tax-exempt hospital FAP disclosure & AGB limitation
    if not claim.fap_policy_disclosed:
        findings.append(
            AuditFinding(
                rule_id="irs_501r_fap_not_disclosed",
                category="IRS Section 501(r)",
                title="Missing Plain-Language Financial Assistance Policy Disclosure",
                citation="26 U.S.C. § 501(r)(4); 26 C.F.R. § 1.501(r)-4",
                severity="high",
                description=(
                    "Billing statement or notice failed to include conspicuous notice and plain-language "
                    "summary of the hospital's Financial Assistance Policy."
                ),
                recommended_action="Request FAP policy, application, and AGB calculation via Template D.",
                recommended_template="D",
            )
        )

    if claim.agb_cap_amount > ZERO and claim.demanded_amount > claim.agb_cap_amount:
        excess = claim.demanded_amount - claim.agb_cap_amount
        findings.append(
            AuditFinding(
                rule_id="irs_501r_agb_cap_exceeded",
                category="IRS Section 501(r)",
                title="Demanded Balance Exceeds Amounts Generally Billed (AGB) Cap",
                citation="26 U.S.C. § 501(r)(5)",
                severity="high",
                description=(
                    f"Hospital demands ${claim.demanded_amount}, exceeding the disclosed AGB cap "
                    f"of ${claim.agb_cap_amount} by ${excess}. FAP-eligible patients cannot be charged "
                    "more than AGB for emergency or medically necessary care."
                ),
                recommended_action="Demand AGB recalculation and write-off of excess balance via Template D.",
                recommended_template="D",
                potential_overcharge=excess,
                evidence={
                    "demanded_amount": str(claim.demanded_amount),
                    "agb_cap_amount": str(claim.agb_cap_amount),
                },
            )
        )

    return findings
