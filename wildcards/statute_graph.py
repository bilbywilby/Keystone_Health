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


def resolve_deadline(carc: str, rarc: str) -> str | None:
    """Return the first applicable deadline key, or None."""
    key = carc or rarc
    return DEADLINE_TREE.get(key)