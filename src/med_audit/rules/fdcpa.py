"""FDCPA statutory compliance rule handler (15 U.S.C. § 1692g, § 1692e)."""

from __future__ import annotations

from typing import Any

from ..models import AuditFinding, SanitizedClaim
from ..registry import default_registry


@default_registry.register(
    rule_id="fdcpa_compliance",
    category="Statutory Compliance and Legal Framework",
    description="Fair Debt Collection Practices Act validation, dispute moratorium, and misrepresentation checks",
    order=10,
)
def evaluate_fdcpa(claim: SanitizedClaim, config: dict[str, Any]) -> list[AuditFinding]:
    """Evaluate FDCPA requirements for third-party debt collectors."""
    if claim.debt_holder_type != "third_party_collector":
        return []

    limits = config.get("statutory_limits", {}).get("fdcpa", {})
    notice_days = int(limits.get("validation_notice_days", 5))
    dispute_window_days = int(limits.get("dispute_window_days", 30))

    findings: list[AuditFinding] = []

    # 1. Validation Notice (15 U.S.C. § 1692g)
    if claim.initial_collection_contact_date is not None:
        if claim.validation_notice_sent_date is None:
            elapsed = (claim.audit_date - claim.initial_collection_contact_date).days
            if elapsed > notice_days:
                findings.append(
                    AuditFinding(
                        rule_id="fdcpa_validation_notice_missing",
                        category="FDCPA",
                        title="Missing Written Validation Notice Within 5 Days",
                        citation="15 U.S.C. § 1692g(a)",
                        severity="high",
                        description=(
                            f"Initial collection contact occurred {elapsed} days prior to audit "
                            f"without a recorded written validation notice (required within {notice_days} days)."
                        ),
                        recommended_action="Send Template A-1 FDCPA written debt validation demand immediately.",
                        recommended_template="A-1",
                        evidence={
                            "days_since_initial_contact": elapsed,
                            "statutory_limit_days": notice_days,
                        },
                    )
                )
        else:
            delay = (claim.validation_notice_sent_date - claim.initial_collection_contact_date).days
            if delay > notice_days:
                findings.append(
                    AuditFinding(
                        rule_id="fdcpa_validation_notice_late",
                        category="FDCPA",
                        title="Late Written Validation Notice",
                        citation="15 U.S.C. § 1692g(a)",
                        severity="medium",
                        description=(
                            f"Validation notice was sent {delay} days after initial contact, "
                            f"exceeding the {notice_days}-day statutory deadline."
                        ),
                        recommended_action="Document late notice and issue Template A-1 validation demand.",
                        recommended_template="A-1",
                        evidence={"notice_delay_days": delay, "statutory_limit_days": notice_days},
                    )
                )

    if claim.validation_notice_missing_elements:
        findings.append(
            AuditFinding(
                rule_id="fdcpa_validation_elements_defective",
                category="FDCPA",
                title="Defective FDCPA Validation Notice Elements",
                citation="15 U.S.C. § 1692g(a)(1)-(5)",
                severity="high",
                description=(
                    "Validation notice omits required statutory disclosures (debt amount, "
                    "current creditor name, or 30-day dispute/verification rights)."
                ),
                recommended_action="Issue Template A-1 demanding full statutory validation.",
                recommended_template="A-1",
            )
        )

    # Active 30-day dispute window check
    if claim.validation_notice_sent_date is not None and claim.written_dispute_sent_date is None:
        days_since_notice = (claim.audit_date - claim.validation_notice_sent_date).days
        if 0 <= days_since_notice <= dispute_window_days:
            days_left = dispute_window_days - days_since_notice
            findings.append(
                AuditFinding(
                    rule_id="fdcpa_active_dispute_window",
                    category="FDCPA",
                    title="Active 30-Day FDCPA Dispute Window Open",
                    citation="15 U.S.C. § 1692g(b)",
                    severity="low",
                    description=(
                        f"{days_left} days remain in the {dispute_window_days}-day validation dispute window. "
                        "Sending a written dispute now mandates cessation of collection until verified."
                    ),
                    recommended_action="Send Template A-1 via certified mail before the 30-day window closes.",
                    recommended_template="A-1",
                    evidence={"days_remaining": days_left},
                )
            )

    # 2. Cease Collection during 30-day dispute window (15 U.S.C. § 1692g(b))
    if claim.continued_collection_during_dispute:
        timely_dispute = True
        if (
            claim.validation_notice_sent_date is not None
            and claim.written_dispute_sent_date is not None
        ):
            timely_dispute = (
                claim.written_dispute_sent_date - claim.validation_notice_sent_date
            ).days <= dispute_window_days
        findings.append(
            AuditFinding(
                rule_id="fdcpa_cease_collection_violation",
                category="FDCPA",
                title="Continued Collection During Pending Validation Dispute",
                citation="15 U.S.C. § 1692g(b)",
                severity="critical" if timely_dispute else "high",
                description=(
                    "Collector continued collection activity after a written dispute without "
                    "first mailing debt verification."
                ),
                recommended_action="Send Template A-1 cease-collection notice and preserve evidence for CFPB/AG complaint.",
                recommended_template="A-1",
                evidence={"timely_30_day_dispute": timely_dispute},
            )
        )

    # 3. Prohibited false or misleading representations (15 U.S.C. § 1692e)
    if claim.false_or_misleading_representation:
        findings.append(
            AuditFinding(
                rule_id="fdcpa_false_representations",
                category="FDCPA",
                title="Prohibited False or Misleading Collection Representations",
                citation="15 U.S.C. § 1692e",
                severity="critical",
                description=(
                    "Collector made false, deceptive, or misleading representations regarding "
                    "the character, amount, or legal status of the alleged medical debt."
                ),
                recommended_action="Demand written verification via Template A-1 and document misrepresentation.",
                recommended_template="A-1",
            )
        )

    return findings
