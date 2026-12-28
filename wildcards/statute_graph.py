"""CARC/RARC -> rule nodes & deadline/action hints (stdlib-only).

Informational only. Code meanings/actions are curated starters; verify against
current payer contracts, EOBs, and authoritative code lists before use.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Keys use non-breaking hyphen U+2011 to match common payer text; ASCII '-' is normalized.
CARC_MAP = {
    "CO\u201116": "Claim/service lacks information or has submission/billing error (review remark details).",
    "CO\u201129": "Time limit for filing has expired.",
    "CO\u201145": "Charge exceeds fee schedule/maximum allowable/contracted arrangement.",
    "CO\u201197": "Payment adjusted; benefit for this service included in another service/payment.",
    "CO\u2011197": "Payment denied/reduced for absence of precertification/authorization.",
    "MA\u201150": "Missing prior authorization.",
    "OA\u201128": "Service not covered when performed/billed under these circumstances.",
    "PR\u20111": "Deductible amount.",
}

RARC_MAP = {
    "1": "Deductible amount",
    "2": "Coinsurance amount",
    "3": "Co-payment amount",
    "4": "Procedure code inconsistent with modifier or modifier missing.",
    "N130": "Consult plan benefit documents/guidelines for information about restrictions.",
    "MA130": "Missing/incomplete/invalid claim information (see payer notice).",
}

DEADLINE_TREE = {
    "CO\u201116": "appeal_internal",
    "CO\u201129": "timely_filing_review",
    "CO\u201145": "contract_rate_review",
    "CO\u2011197": "prior_auth_appeal",
    "MA\u201150": "resubmit_auth",
    "OA\u201128": "coverage_appeal_or_external_review",
}

def _load_resource() -> dict[str, Any]:
    here = Path(__file__).resolve().parent
    candidates = [
        here / "fixtures" / "carc_rarc_starter.json",
        here.parent / "Health" / "resources" / "carc_rarc_starter.json",
    ]
    for c in candidates:
        if c.is_file():
            try:
                obj = json.loads(c.read_text(encoding="utf-8"))
                if isinstance(obj, dict):
                    return obj
            except Exception:
                return {}
    return {}


_RESOURCE = _load_resource()

# Merge resource into maps (resource wins for meaning/deadline_key if valid)
def _merge_maps() -> None:
    carc = _RESOURCE.get("carc")
    if isinstance(carc, dict):
        for k, v in carc.items():
            nk = _norm_code(str(k))
            if not nk or not isinstance(v, dict):
                continue
            meaning = v.get("meaning")
            if isinstance(meaning, str) and meaning.strip():
                CARC_MAP[nk] = meaning.strip()
            dk = v.get("deadline_key")
            if isinstance(dk, str) and dk.strip():
                DEADLINE_TREE[nk] = dk.strip()
    rarc = _RESOURCE.get("rarc")
    if isinstance(rarc, dict):
        for k, v in rarc.items():
            nk = _norm_code(str(k))
            if not nk or not isinstance(v, dict):
                continue
            meaning = v.get("meaning")
            if isinstance(meaning, str) and meaning.strip():
                RARC_MAP[nk] = meaning.strip()

EVIDENCE_CHECKLIST = {
    "appeal_internal": ["EOB/denial letter", "claim submission proof", "itemized bill", "supporting medical records"],
    "timely_filing_review": ["original submission proof", "payer receipt/acceptance", "clearinghouse logs", "good-cause/tolling evidence if any"],
    "contract_rate_review": ["contract/fee schedule excerpt if available", "EOB allowed amount", "coding/modifier support"],
    "prior_auth_appeal": ["auth request/approval", "clinical notes showing urgency/necessity", "payer auth policy reference"],
    "resubmit_auth": ["prior auth number/record", "corrected claim", "clinical documentation"],
    "coverage_appeal_or_external_review": ["plan/SPD coverage section", "denial letter", "medical necessity letter", "external review rights notice"],
}


_MAPS_MERGED = False

def _ensure_merged() -> None:
    global _MAPS_MERGED
    if not _MAPS_MERGED:
        _merge_maps()
        _MAPS_MERGED = True


def _norm_code(v: str | None) -> str | None:
    if v is None:
        return None
    v = str(v).strip().upper()
    if not v:
        return None
    # normalize common hyphens/dashes to non-breaking hyphen used in maps
    for ch in ("-", "\u2010", "\u2011", "\u2012", "\u2013", "\u2212"):
        v = v.replace(ch, "\u2011")
    v = " ".join(v.split())
    return v


def resolve_deadline(carc: str | None, rarc: str | None) -> str | None:
    """Return the first applicable deadline key, or None."""
    _ensure_merged()
    key = _norm_code(carc) or _norm_code(rarc)
    return DEADLINE_TREE.get(key)


def explain_denial(carc: str | None, rarc: str | None) -> dict[str, Any]:
    """Explain CARC/RARC with next-action hints (stdlib-only, non-authoritative)."""
    _ensure_merged()
    carc_n = _norm_code(carc)
    rarc_n = _norm_code(rarc)
    actions: list[str] = []
    conflicts: list[str] = []
    evidence: list[str] = []

    if carc_n == "CO\u201116":
        actions.append("Check timely filing / contract limit; gather proof of original submission.")
    if carc_n == "CO\u201129":
        actions.append("Verify filing-date evidence and payer receipt timeline; check appeal/tolling rights.")
    if carc_n == "CO\u201145":
        actions.append("Compare allowed amount to contract/fee schedule; request pricing basis in writing.")
    if carc_n == "CO\u201197":
        actions.append("Identify primary/bundled service; review NCCI/PTP edits and modifier support.")
        conflicts.append("Bundling/primary-payment adjustment: confirm no separate payable service was wrongly absorbed.")
    if carc_n == "CO\u2011197" or carc_n == "MA\u201150":
        actions.append("Request missing prior authorization documentation and resubmit/appeal.")
    if carc_n == "OA\u201128":
        actions.append("Review coverage terms and consider internal/external review appeal.")

    if rarc_n == "1":
        actions.append("Request itemization of deductible/finance application and authority basis.")
    if rarc_n == "2":
        actions.append("Verify filing-date evidence and payer receipt timeline.")
    if rarc_n == "4":
        actions.append("Check CPT/modifier pairing and resubmit with corrected coding evidence.")
    if rarc_n in ("N130", "MA130"):
        actions.append("Request the specific missing information and keep proof of response.")

    if carc_n and rarc_n and carc_n in DEADLINE_TREE:
        conflicts.append("CARC and RARC both present; prioritize CARC-specific deadline but preserve RARC evidence.")
    if carc_n == "CO\u201197" and rarc_n in ("N130", "MA130"):
        conflicts.append("Bundling adjustment with information/remittance remark: ask for line-level bundling rationale.")

    deadline_key = resolve_deadline(carc_n, rarc_n)
    if deadline_key:
        evidence = list(EVIDENCE_CHECKLIST.get(deadline_key, []))

    return {
        "schema_version": "1.0",
        "carc": carc_n,
        "carc_meaning": CARC_MAP.get(carc_n),
        "rarc": rarc_n,
        "rarc_meaning": RARC_MAP.get(rarc_n),
        "deadline_key": deadline_key,
        "actions": actions,
        "conflicts": conflicts,
        "evidence_checklist": evidence,
        "known_carc": carc_n in CARC_MAP if carc_n else None,
        "known_rarc": rarc_n in RARC_MAP if rarc_n else None,
        "review_required": True,
        "not_authoritative": True,
    }
