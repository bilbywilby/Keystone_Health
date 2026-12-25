"""Strategic denial coding detection (CARC/RARC/ABN scoring)."""

from __future__ import annotations

from typing import Any

from ..models import AuditFinding, SanitizedClaim
from ..registry import default_registry
from ..text_security import rationale_is_vague


STRATEGIC_CARC_RARC_PAIRS = {
    ("CO-50", "N130"),  # med-necessity denial, no specific policy cited
    ("CO-11", "N130"),  # coding mismatch, no specific defect
    ("CO-16", "N130"),  # missing info, generic pointer
    ("PR-204", "N130"),  # patient responsibility, generic pointer
}

VAGUE_CARCS = frozenset({"OA-99", "CO-99", "PR-99"})


def strategic_score(
    carc_code: str,
    rarc_code: str,
    abn_on_file: bool = True,
    denial_rationale_text: str = "",
) -> dict[str, Any]:
    """Compute strategic denial score and triggered signals for a claim line."""
    carc = (carc_code or "").strip().upper()
    rarc = (rarc_code or "").strip().upper()
    score = 0
    signals: list[str] = []

    if (carc, rarc) in STRATEGIC_CARC_RARC_PAIRS:
        score += 2
        signals.append(f"strategic_pair:{carc}+{rarc}")
    if carc in VAGUE_CARCS:
        score += 3
        signals.append(f"vague_carc:{carc}")
    if rarc == "N130":
        score += 1
        signals.append("generic_rarc:N130")
    if carc == "PR-204" and not abn_on_file:
        score += 2
        signals.append("pr204_missing_abn")
    if denial_rationale_text.strip() and rationale_is_vague(denial_rationale_text):
        score += 2
        signals.append("vague_rationale_text")

    return {"score": score, "signals": signals}


@default_registry.register(
    rule_id="strategic_denial_scoring",
    category="Data Integrity & Strategic Denial Audit",
    description="Scores strategic CARC/RARC pairs (e.g., CO-50/N130, OA-99) and missing ABN shifts (PR-204)",
    order=27,
)
def evaluate_strategic_denial(
    claim: SanitizedClaim, config: dict[str, Any]
) -> list[AuditFinding]:
    """Flag high-confidence strategic denial coding and invalid PR-204 shifts."""
    carc = (claim.carc_code or "").strip().upper()
    rarc = (claim.rarc_code or "").strip().upper()
    if not carc and not rarc:
        return []

    findings: list[AuditFinding] = []
    res = strategic_score(
        carc_code=carc,
        rarc_code=rarc,
        abn_on_file=claim.abn_on_file,
        denial_rationale_text=claim.denial_rationale_text,
    )
    score = int(res["score"])
    signals = res["signals"]

    if carc == "PR-204" and not claim.abn_on_file:
        findings.append(
            AuditFinding(
                rule_id="pr204_missing_abn",
                category="Strategic Denial Audit",
                title="PR-204 Patient Responsibility Shift Without Signed ABN",
                citation="CMS ABN / X12 835 PR-204",
                severity="high",
                description=(
                    "Claim assigns patient responsibility (PR-204) without a signed Advance "
                    "Beneficiary Notice (ABN) on file."
                ),
                recommended_action="Dispute invalid patient-liability shift via Template A-2 / E.",
                recommended_template="E" if claim.state == "PA" else "A-2",
                evidence={"carc_code": carc, "abn_on_file": False},
            )
        )

    if score >= 5:
        findings.append(
            AuditFinding(
                rule_id="strategic_denial_high_confidence",
                category="Strategic Denial Audit",
                title=f"High-Confidence Strategic Denial Signal (Score {score})",
                citation="CARC/RARC Specificity & CMS-0057-F Benchmark",
                severity="high",
                description=(
                    f"Claim scored {score} for strategic denial coding ({', '.join(signals)}). "
                    "Generic or catch-all codes mask specific coverage criteria."
                ),
                recommended_action="Request clinical criteria / claim file and escalate via Template E or A-2.",
                recommended_template="E" if claim.state == "PA" else "A-2",
                evidence={"strategic_score": score, "signals": signals},
            )
        )
    elif score >= 3:
        findings.append(
            AuditFinding(
                rule_id="strategic_denial_flagged",
                category="Strategic Denial Audit",
                title=f"Strategic Denial Coding Flagged (Score {score})",
                citation="CARC/RARC Specificity Benchmark",
                severity="medium",
                description=(
                    f"Claim scored {score} ({', '.join(signals)}), indicating weak or generic denial coding."
                ),
                recommended_action="Verify specific plan criteria and consider external appeal.",
                recommended_template="E" if claim.state == "PA" else "A-2",
                evidence={"strategic_score": score, "signals": signals},
            )
        )

    return findings
