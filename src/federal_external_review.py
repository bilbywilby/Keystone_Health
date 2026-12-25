"""Federal external review resolution for self-funded plan facts.

Product logic for review routing, not legal advice: every rule needs counsel
confirmation against 29 CFR 2590.715-2719 / 45 CFR 147.136 and the plan's SPD
before it drives a real deadline.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

TrackStatus = str

ELIGIBLE_CLINICAL_OR_NSA_BASES = frozenset(
    {
        "CLINICAL",
        "MEDICAL_NECESSITY",
        "RESCISSION",
        "NSA_COST_SHARING",
    }
)

EXCLUDED_ELIGIBILITY_BASES = frozenset(
    {
        "ELIGIBILITY",
        "PLAN_ELIGIBILITY",
        "ADMINISTRATIVE_ELIGIBILITY",
    }
)

EXHAUSTED_STATES = frozenset(
    {
        "TRUE",
        "DEEMED_EXHAUSTED",
        "WAIVED",
        "EXPEDITED_CONCURRENT",
    }
)

NOT_EXHAUSTED_STATES = frozenset({"FALSE", "NOT_EXHAUSTED", "PENDING", "IN_PROGRESS"})


def _normalize_optional_bool(value: Any) -> bool | None:
    """Normalize bool or string truthy/falsy tokens without guessing on unknown values."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        cleaned = value.strip().upper()
        if cleaned in {"TRUE", "YES", "1"}:
            return True
        if cleaned in {"FALSE", "NO", "0"}:
            return False
    return None


def _normalize_token(value: Any) -> str | None:
    """Normalize string enum tokens to uppercase or return None when missing/unknown."""
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    cleaned = value.strip().upper()
    if not cleaned or cleaned in {"UNKNOWN", "UNSPECIFIED", "NONE", "NULL"}:
        return None
    return cleaned


def _nested_value(facts: Mapping[str, Any], *path: str) -> Any:
    """Return a value from a nested mapping path, or None when absent."""
    node: Any = facts
    for key in path:
        if not isinstance(node, Mapping):
            return None
        node = node.get(key)
        if node is None:
            return None
    return node


def _override_flag(
    facts: Mapping[str, Any],
    nested_path: tuple[str, ...],
    *flat_keys: str,
) -> bool | None:
    """Nested appeal fields win over flat aliases (more specific input wins)."""
    nested = _nested_value(facts, *nested_path)
    if nested is not None:
        return _normalize_optional_bool(nested)
    for key in flat_keys:
        value = _normalize_optional_bool(facts.get(key))
        if value is not None:
            return value
    return None


def normalize_exhaustion(facts: Mapping[str, Any]) -> bool | None:
    """Resolve internalAppealExhausted including deemed exhaustion or expedited exceptions."""
    deemed = _override_flag(facts, ("appeal", "deemedExhausted"), "deemedExhausted")
    expedited = _override_flag(
        facts,
        ("appeal", "expeditedRequested"),
        "expeditedRequested",
        "expeditedExternalReviewEligible",
    )
    waived = _override_flag(
        facts,
        ("appeal", "internal", "waived"),
        "internalAppealWaived",
    )
    if deemed is True or expedited is True or waived is True:
        # An explicit deemed/expedited/waived determination wins over "not yet finished".
        return True

    raw = facts.get("internalAppealExhausted")
    token = ("TRUE" if raw else "FALSE") if isinstance(raw, bool) else _normalize_token(raw)
    if token in EXHAUSTED_STATES:
        return True
    if token in NOT_EXHAUSTED_STATES:
        return False
    return None


def resolve_self_funded_federal_external_review(facts: Mapping[str, Any]) -> TrackStatus:
    """Resolve FEDERAL_EXTERNAL_REVIEW to 'Applicable', 'Excluded', or 'Indeterminate'.

    Evaluates `grandfatheredStatus`, `denialBasis` and `internalAppealExhausted`
    deterministically, and preserves 'Indeterminate' whenever required facts are
    missing, ambiguous, or awaiting plan/notice verification.
    """
    funding_type = _normalize_token(facts.get("fundingType"))
    if funding_type is None:
        return "Indeterminate"
    if funding_type == "FULLY_INSURED":
        return "Excluded"
    if funding_type != "SELF_FUNDED":
        return "Indeterminate"  # e.g. level-funded: needs a human call

    grandfathered = _normalize_token(facts.get("grandfatheredStatus"))
    voluntary_review = _normalize_optional_bool(facts.get("voluntaryExternalReviewOffered"))

    if grandfathered == "GRANDFATHERED":
        if voluntary_review is False:
            return "Excluded"
        if voluntary_review is None:
            return "Indeterminate"
        # voluntary_review is True: continue through denialBasis and exhaustion.
    elif grandfathered != "NON_GRANDFATHERED":
        return "Indeterminate"

    denial_basis = _normalize_token(facts.get("denialBasis"))
    if denial_basis is None:
        return "Indeterminate"
    if denial_basis in EXCLUDED_ELIGIBILITY_BASES:
        return "Excluded"
    if denial_basis not in ELIGIBLE_CLINICAL_OR_NSA_BASES:
        # Covers mixed clinical/benefit notices, benefit caps, or unmapped bases.
        return "Indeterminate"

    exhausted = normalize_exhaustion(facts)
    if exhausted is None:
        return "Indeterminate"
    if not exhausted:
        return "Excluded"

    return "Applicable"


def apply_self_funded_federal_review(
    facts: Mapping[str, Any],
    tracks: dict[str, TrackStatus] | None = None,
) -> dict[str, TrackStatus]:
    """Update or construct a track map with the resolved FEDERAL_EXTERNAL_REVIEW status."""
    resolved = dict(tracks) if tracks is not None else {}
    resolved["FEDERAL_EXTERNAL_REVIEW"] = resolve_self_funded_federal_external_review(facts)
    return resolved
