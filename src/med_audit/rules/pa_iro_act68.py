"""Pennsylvania IRO External Review, Act 68 (CO-50/N130), and Wage Garnishment rules."""

from __future__ import annotations

from typing import Any

from ..models import AuditFinding, SanitizedClaim, add_months_safe
from ..registry import default_registry


@default_registry.register(
    rule_id="pa_iro_act68_and_protections",
    category="Pennsylvania Consumer Protections & IRO",
    description="PA Act 68 (CO-50/N130) medical necessity, 4-month IRO deadline, 2025 TiC gap, and 42 Pa.C.S. § 8127 wage garnishment ban",
    order=25,
)
def evaluate_pa_iro_act68(claim: SanitizedClaim, config: dict[str, Any]) -> list[AuditFinding]:
    """Evaluate Pennsylvania-specific IRO, Act 68, ERISA, and wage garnishment protections."""
    if claim.state != "PA":
        return []

    cfg = config.get("statutory_limits", {}).get("pa_iro_act68", {})
    ext_months = int(cfg.get("external_review_months", 4))
    act68_citation = str(cfg.get("act68_citation", "40 P.S. § 991.2101 et seq. (PA Act 68 of 1998)"))
    wg_citation = str(cfg.get("wage_garnishment_ban_citation", "42 Pa.C.S. § 8127"))
    iro_url = str(cfg.get("iro_portal_url", "https://www.pa.gov/reviewmyclaim"))
    int_pct = str(cfg.get("tic_2025_internal_overturn_pct", "35.7"))
    ext_pct = str(cfg.get("tic_2025_external_overturn_pct", "48.0"))
    gap_pct = str(cfg.get("tic_2025_gap_pct", "12.3"))

    findings: list[AuditFinding] = []

    # 1. PA Wage Garnishment Ban (42 Pa.C.S. § 8127)
    if claim.wage_garnishment_threatened:
        findings.append(
            AuditFinding(
                rule_id="pa_wage_garnishment_ban_violation",
                category="PA Consumer Protection",
                title="Prohibited Threat of Wage Garnishment for Consumer Medical Debt",
                citation=f"{wg_citation} & 73 P.S. § 2270.4",
                severity="critical",
                description=(
                    "Pennsylvania bans wage garnishment for all consumer debts under 42 Pa.C.S. § 8127. "
                    "Threatening wage garnishment is an unlawful collection practice. "
                    "(Note: Residual risk of bank account levy remains only if a court judgment is entered.)"
                ),
                recommended_action=(
                    "Send cease-and-desist / dispute notice citing 42 Pa.C.S. § 8127 and report threat "
                    "to the PA Attorney General."
                ),
                recommended_template=(
                    "A-1" if claim.debt_holder_type == "third_party_collector" else "A-2"
                ),
                evidence={"bank_levy_residual_risk": True},
            )
        )

    # 2. Act 68 of 1998 (CO-50 + N130 / uncited medical-necessity denial)
    carc = claim.carc_code.strip().upper()
    rarc = claim.rarc_code.strip().upper()
    is_med_necessity = carc in {"CO-50", "50", "PR-50", "OA-50"} or "50" == carc.split("-")[-1]
    lacks_criteria = ("N130" in rarc) or (not claim.medical_necessity_criteria_cited)

    if is_med_necessity and lacks_criteria:
        findings.append(
            AuditFinding(
                rule_id="pa_act68_co50_n130_violation",
                category="PA Act 68 & External Review",
                title="PA Act 68 Violation: Medical Necessity Denial Without Cited Criteria (CO-50 / N130)",
                citation=act68_citation,
                severity="critical",
                description=(
                    "Claim reflects a medical-necessity denial (CO-50) lacking specific clinical criteria "
                    "(RARC N130 / uncited standards). PA Act 68 of 1998 requires covered services to be "
                    "evaluated 'based on accepted medical standards and not on the basis of financial "
                    "considerations alone,' giving a statutory basis to challenge the denial."
                ),
                recommended_action=(
                    f"Generate Template E citing PA Act 68 and file for binding state-run External Review "
                    f"at {iro_url}."
                ),
                recommended_template="E",
                evidence={
                    "carc_code": carc or "CO-50",
                    "rarc_code": rarc or "N130",
                    "medical_necessity_criteria_cited": claim.medical_necessity_criteria_cited,
                },
            )
        )

    # 3. 4-Month PA External Review (IRO) Deadline Tracker & 2025 TiC Gap Signal
    trigger_date = claim.internal_appeal_denied_date or claim.denial_notice_date
    if trigger_date is not None:
        iro_deadline = add_months_safe(trigger_date, ext_months)
        days_remaining = (iro_deadline - claim.audit_date).days
        is_open = days_remaining >= 0
        findings.append(
            AuditFinding(
                rule_id="pa_iro_external_review_window",
                category="PA External Review (IRO)",
                title=(
                    f"PA 4-Month External Review (IRO) Window Open ({days_remaining} Days Left)"
                    if is_open
                    else "PA 4-Month External Review (IRO) Deadline Passed"
                ),
                citation=f"{act68_citation}; PA PID External Review",
                severity="medium" if is_open else "low",
                description=(
                    f"4-month external review deadline is {iro_deadline.isoformat()} (from denial/appeal "
                    f"date {trigger_date.isoformat()}). PA's state-run IRO decisions are binding. "
                    f"2025 PID TiC Report benchmark: insurers overturned {int_pct}% internally vs. "
                    f"{ext_pct}% externally ({gap_pct}-point spread)."
                ),
                recommended_action=(
                    f"File binding External Review at {iro_url} before {iro_deadline.isoformat()} using Template E."
                    if is_open
                    else "Verify whether any tolling or delayed-notice exception applies before filing IRO."
                ),
                recommended_template="E",
                evidence={
                    "trigger_date": trigger_date.isoformat(),
                    "iro_deadline": iro_deadline.isoformat(),
                    "days_remaining": days_remaining,
                    "iro_portal_url": iro_url,
                    "tic_2025_internal_overturn_pct": int_pct,
                    "tic_2025_external_overturn_pct": ext_pct,
                    "tic_2025_gap_pct": gap_pct,
                },
            )
        )

    # 4. Self-Funded ERISA Plan ("Ask Your Employer") Check
    if trigger_date is not None or (is_med_necessity and lacks_criteria):
        if claim.erisa_plan_status == "self_funded":
            findings.append(
                AuditFinding(
                    rule_id="pa_iro_erisa_self_funded_exclusion",
                    category="PA External Review (IRO)",
                    title="Self-Funded ERISA Plan Excluded From State PID IRO",
                    citation="ERISA 29 U.S.C. § 1144 / Federal External Review",
                    severity="medium",
                    description=(
                        "Self-funded employer ERISA plans are generally preempted from state-run PA PID "
                        "External Review. Pursue the plan's federal external review process under the ACA / DOL."
                    ),
                    recommended_action="Confirm Summary Plan Description (SPD) federal external review instructions with HR.",
                    evidence={"erisa_plan_status": "self_funded"},
                )
            )
        elif claim.erisa_plan_status == "unknown":
            findings.append(
                AuditFinding(
                    rule_id="pa_iro_ask_employer_erisa",
                    category="PA External Review (IRO)",
                    title="Ask Your Employer: Verify Fully Insured vs. Self-Funded ERISA Status",
                    citation="PA PID IRO Eligibility",
                    severity="low",
                    description=(
                        "Self-funded employer plans are excluded from PA's state-run IRO. Ask your HR/benefits "
                        "administrator whether your plan is fully insured (PA IRO eligible) or self-funded ERISA."
                    ),
                    recommended_action="Check your insurance card or ask HR before submitting to pa.gov/reviewmyclaim.",
                    evidence={"erisa_plan_status": "unknown"},
                )
            )

    return findings
