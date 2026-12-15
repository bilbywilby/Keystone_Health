"""Appeal track router over normalized AppealFacts.

Routes the six appeal / external-review tracks for a member's plan facts.
Federal self-funded external review is delegated to
``src.federal_external_review`` so the resolution rules exist in one place.

Product logic for review routing, not legal advice: every rule needs counsel
confirmation before it drives a real deadline.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from src.federal_external_review import (
    ELIGIBLE_CLINICAL_OR_NSA_BASES,
    EXCLUDED_ELIGIBILITY_BASES,
    normalize_exhaustion,
    resolve_self_funded_federal_external_review,
)

TrackStatus = str

TRACK_NAMES: tuple[str, ...] = (
    "PLAN_INTERNAL_APPEAL",
    "STATE_EXTERNAL_REVIEW",
    "MEDICAID_EXTERNAL_GRIEVANCE",
    "STATE_FAIR_HEARING",
    "FEDERAL_EXTERNAL_REVIEW",
    "FEDERAL_PPDR",
)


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


@dataclass(frozen=True)
class AppealFacts:
    """Normalized input schema for appeal and external review track routing."""

    market: str | None = None
    fundingType: str | None = None
    issuingStateCode: str | None = None
    residenceStateCode: str | None = None
    managedCare: bool | None = None
    grandfatheredStatus: str | None = None
    voluntaryExternalReviewOffered: bool | None = None
    internalAppealExhausted: bool | str | None = None
    deemedExhausted: bool | None = None
    expeditedExternalReviewEligible: bool | None = None
    denialBasis: str | None = None
    isSurpriseBillOrPpdrEligible: bool | None = None

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any] | AppealFacts) -> AppealFacts:
        """Build an AppealFacts instance from a mapping or return an existing instance."""
        if isinstance(raw, cls):
            return raw
        return cls(
            market=_normalize_token(raw.get("market")),
            fundingType=_normalize_token(raw.get("fundingType")),
            issuingStateCode=_normalize_token(raw.get("issuingStateCode")),
            residenceStateCode=_normalize_token(raw.get("residenceStateCode")),
            managedCare=_normalize_optional_bool(raw.get("managedCare")),
            grandfatheredStatus=_normalize_token(raw.get("grandfatheredStatus")),
            voluntaryExternalReviewOffered=_normalize_optional_bool(
                raw.get("voluntaryExternalReviewOffered")
            ),
            internalAppealExhausted=raw.get("internalAppealExhausted"),
            deemedExhausted=_normalize_optional_bool(raw.get("deemedExhausted")),
            expeditedExternalReviewEligible=_normalize_optional_bool(
                raw.get("expeditedExternalReviewEligible")
            ),
            denialBasis=_normalize_token(raw.get("denialBasis")),
            isSurpriseBillOrPpdrEligible=_normalize_optional_bool(
                raw.get("isSurpriseBillOrPpdrEligible")
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert normalized attributes to a plain dictionary."""
        return {
            "market": self.market,
            "fundingType": self.fundingType,
            "issuingStateCode": self.issuingStateCode,
            "residenceStateCode": self.residenceStateCode,
            "managedCare": self.managedCare,
            "grandfatheredStatus": self.grandfatheredStatus,
            "voluntaryExternalReviewOffered": self.voluntaryExternalReviewOffered,
            "internalAppealExhausted": self.internalAppealExhausted,
            "deemedExhausted": self.deemedExhausted,
            "expeditedExternalReviewEligible": self.expeditedExternalReviewEligible,
            "denialBasis": self.denialBasis,
            "isSurpriseBillOrPpdrEligible": self.isSurpriseBillOrPpdrEligible,
        }


def _resolve_state_external_review(
    normalized: AppealFacts,
    fact_map: dict[str, Any],
) -> TrackStatus:
    """Resolve PID commercial external review for PA fully insured plans."""
    if normalized.issuingStateCode != "PA":
        return "Excluded"
    if normalized.market in {"MEDICAID", "CHIP"}:
        return "Excluded"
    if normalized.fundingType == "SELF_FUNDED":
        return "Excluded"
    if normalized.fundingType not in {None, "FULLY_INSURED"}:
        return "Indeterminate"

    basis = normalized.denialBasis
    if basis is None:
        return "Indeterminate"
    if basis in EXCLUDED_ELIGIBILITY_BASES or basis in {"BENEFIT", "BENEFIT_LIMIT", "ADMINISTRATIVE"}:
        return "Excluded"
    if basis not in ELIGIBLE_CLINICAL_OR_NSA_BASES:
        # Mixed or unparsed denial bases remain Indeterminate.
        return "Indeterminate"

    exhausted = normalize_exhaustion(fact_map)
    if exhausted is None:
        return "Indeterminate"
    if not exhausted:
        return "Excluded"

    return "Applicable"


def _resolve_medicaid_tracks(normalized: AppealFacts) -> tuple[TrackStatus, TrackStatus]:
    """Resolve (MEDICAID_EXTERNAL_GRIEVANCE, STATE_FAIR_HEARING) for PA Medicaid/CHIP."""
    if normalized.issuingStateCode != "PA":
        return ("Excluded", "Excluded")

    if normalized.market == "MEDICAID":
        if normalized.managedCare is True:
            return ("Applicable", "Applicable")
        if normalized.managedCare is False:
            return ("Excluded", "Indeterminate")
        return ("Indeterminate", "Indeterminate")

    if normalized.market == "CHIP":
        if normalized.managedCare is True:
            return ("Applicable", "Indeterminate")
        if normalized.managedCare is False:
            return ("Excluded", "Indeterminate")
        return ("Indeterminate", "Indeterminate")

    return ("Excluded", "Excluded")


def _resolve_federal_ppdr(normalized: AppealFacts) -> TrackStatus:
    """Resolve FEDERAL_PPDR when explicitly flagged, else Indeterminate/Excluded."""
    if normalized.isSurpriseBillOrPpdrEligible is True:
        return "Applicable"
    if normalized.isSurpriseBillOrPpdrEligible is False:
        return "Excluded"
    return "Indeterminate"


def _resolve_federal_external_review(
    normalized: AppealFacts,
    fact_map: dict[str, Any],
) -> TrackStatus:
    """Medicaid/CHIP use the state process; commercial plans use the federal resolver."""
    if normalized.market in {"MEDICAID", "CHIP"}:
        return "Excluded"
    return resolve_self_funded_federal_external_review(fact_map)


def route_tracks(facts: Mapping[str, Any] | AppealFacts) -> dict[str, TrackStatus]:
    """Route all appeal and external-review tracks from normalized AppealFacts."""
    normalized = AppealFacts.from_mapping(facts)
    fact_map = normalized.to_dict()

    medicaid_grievance, fair_hearing = _resolve_medicaid_tracks(normalized)

    return {
        "PLAN_INTERNAL_APPEAL": "Applicable",
        "STATE_EXTERNAL_REVIEW": _resolve_state_external_review(normalized, fact_map),
        "MEDICAID_EXTERNAL_GRIEVANCE": medicaid_grievance,
        "STATE_FAIR_HEARING": fair_hearing,
        "FEDERAL_EXTERNAL_REVIEW": _resolve_federal_external_review(normalized, fact_map),
        "FEDERAL_PPDR": _resolve_federal_ppdr(normalized),
    }
