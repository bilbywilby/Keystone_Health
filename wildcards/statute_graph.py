"""CARC/RARC → rule nodes & deadline action trees (stdlib‑only)."""

CARC_MAP = {
    "CO‑16": "Claim exceeds contract limit",
    "MA‑50": "Missing prior authorization",
    "OA‑28": "Service not covered",
}

RARC_MAP = {
    "1": "Interest/finance charge",
    "2": "Timely filing limit",
    "3": "Patient responsibility",
}

DEADLINE_TREE = {
    "CO‑16": "appeal_internal",
    "MA‑50": "re submit auth",
    "OA‑28": "file external review",
}


def _norm_code(v: str | None) -> str | None:
    if not v: return None
    v = str(v).strip()
    return v.replace("-", "\u2011") if v else None


def resolve_deadline(carc: str, rarc: str) -> str | None:
    """Return the first applicable deadline key, or None."""
    key = _norm_code(carc) or _norm_code(rarc)
    return DEADLINE_TREE.get(key)


def explain_denial(carc: str | None, rarc: str | None) -> dict[str, object]:
    """Explain CARC/RARC with next-action hints (stdlib-only, non-authoritative)."""
    carc = _norm_code(carc)
    rarc = _norm_code(rarc)
    actions = []
    conflicts = []
    if carc == "CO-16":
        actions.append("Check timely filing / contract limit; gather proof of original submission.")
    if carc == "MA-50":
        actions.append("Request missing prior authorization documentation and resubmit.")
    if carc == "OA-28":
        actions.append("Review coverage terms and consider external review/appeal.")
    if rarc == "1":
        actions.append("Request itemization of interest/finance charges and authority basis.")
    if rarc == "2":
        actions.append("Verify filing-date evidence and payer receipt timeline.")
    if carc and rarc and carc in DEADLINE_TREE:
        conflicts.append("CARC and RARC both present; prioritize CARC-specific deadline but preserve RARC evidence.")
    return {
        "carc": carc,
        "carc_meaning": CARC_MAP.get(carc),
        "rarc": rarc,
        "rarc_meaning": RARC_MAP.get(rarc),
        "deadline_key": resolve_deadline(carc, rarc),
        "actions": actions,
        "conflicts": conflicts,
        "review_required": True,
    }