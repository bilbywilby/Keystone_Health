"""Denial rationale homoglyph spoofing and vague-placeholder detection rule."""

from __future__ import annotations

from typing import Any

from ..models import AuditFinding, SanitizedClaim
from ..registry import default_registry
from ..text_security import detect_homoglyphs, rationale_is_vague


@default_registry.register(
    rule_id="denial_rationale_security",
    category="Data Integrity & Rationale Audit",
    description="Detects non-Latin homoglyph spoofing (Cyrillic/Greek/Armenian/Georgian) and vague denial rationales",
    order=28,
)
def evaluate_denial_rationale(claim: SanitizedClaim, config: dict[str, Any]) -> list[AuditFinding]:
    """Audit denial_rationale_text for homoglyph spoofing and vague placeholders."""
    text = (claim.denial_rationale_text or "").strip()
    if not text:
        return []

    findings: list[AuditFinding] = []
    homoglyphs = detect_homoglyphs(text)
    if homoglyphs:
        findings.append(
            AuditFinding(
                rule_id="rationale_homoglyph_spoofing",
                category="Data Integrity & Rationale Audit",
                title="Homoglyph / Confusable Characters Detected in Denial Text",
                citation="UTS #39 Confusable Detection",
                severity="high",
                description=(
                    f"Detected {len(homoglyphs)} non-Latin confusable character(s) in denial rationale "
                    "(e.g., Cyrillic, Greek, Armenian, or Georgian lookalikes) that can evade naive keyword filters."
                ),
                recommended_action="Flag denial record for manual review and preserve raw text evidence.",
                recommended_template="E" if claim.state == "PA" else "A-2",
                evidence={"homoglyphs": homoglyphs[:10]},
            )
        )

    if rationale_is_vague(text):
        findings.append(
            AuditFinding(
                rule_id="rationale_vague_placeholder",
                category="Data Integrity & Rationale Audit",
                title="Vague or Non-Specific Denial Rationale Detected",
                citation="PA Act 68 (40 P.S. § 991.2101) / ERISA § 503",
                severity="medium",
                description=(
                    "Denial rationale normalizes to an empty, short, or generic placeholder (e.g., "
                    "'OTHER', 'N/A', 'see attached') without citing specific clinical criteria."
                ),
                recommended_action="Challenge denial specificity using Template E (PA IRO) or Template A-2.",
                recommended_template="E" if claim.state == "PA" else "A-2",
                evidence={"raw_length": len(text)},
            )
        )

    return findings
