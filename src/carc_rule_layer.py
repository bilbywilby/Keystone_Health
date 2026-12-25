#!/usr/bin/env python3
"""Compatibility/adapter layer for CARC rule evaluation.

The canonical rule logic lives in ``src.carc_rules``. This module provides the
requested ``carc_rule_layer`` entrypoint and a small additive adapter that
normalizes CARC findings for audit results/JSONL ledgers without mutating
existing audit status semantics.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Mapping

from src.audit_types import AuditViolation, ClaimRecord, NetworkStatus, money
from src.carc_rules import (  # noqa: F401
    CarcAdjustment,
    CarcAuditResult,
    CarcCategory,
    CarcConsistencyRule,
    CarcDefinition,
    audit_carc_adjustments,
    classify_carc,
)

__all__ = [
    "CarcAdjustment",
    "CarcAuditResult",
    "CarcCategory",
    "CarcConsistencyRule",
    "CarcDefinition",
    "StatutoryCitation",
    "audit_carc_adjustments",
    "classify_carc",
    "evaluate_record_carc_findings",
    "extract_rationale_signals",
    "lookup_statutory_citations",
    "resolve_active_citations",
]

# Linear-time, non-capturing, no-lookaround placeholder detection.
RULES_VERSION = "2026.13-pa-nsa-carc-v2"

GFE_PPDR_THRESHOLD_USD = Decimal("400.00")
PA_SB1071_MAX_COINSURANCE = Decimal("0.20")

NSA_BALANCE_BILL_RE = re.compile(
    r"\b(?:no surprises|surprise bill|out[- ]of[- ]network emergency|ancillary|qpa|qualifying payment amount)\b",
    re.IGNORECASE,
)
UNBUNDLED_RE = re.compile(
    r"\b(?:unbundl\w*|mutually exclusive|incidental|ncci|ptp|included in another service)\b",
    re.IGNORECASE,
)
COLLECTIONS_RE = re.compile(
    r"\b(?:collection|collections|debt collector|credit reporting|adverse credit|eca|extraordinary collection)\b",
    re.IGNORECASE,
)
NONPROFIT_HOSPITAL_RE = re.compile(
    r"\b(?:501\s*\(\s*c\s*\)\s*\(\s*3\s*\)|501\s*\(\s*r\s*\)|financial assistance|fap|agb|amount generally billed)\b",
    re.IGNORECASE,
)
FDCPA_REG_F_RE = re.compile(
    r"\b(?:fdcpa|reg(?:ulation)?\s*f|debt validation|validation notice|mini[- ]miranda|false representation)\b",
    re.IGNORECASE,
)
PRICE_TRANSPARENCY_RE = re.compile(
    r"\b(?:machine[- ]readable|standard charge|chargemaster|price transparency|transparency in coverage)\b",
    re.IGNORECASE,
)
APPEAL_RIGHTS_RE = re.compile(
    r"\b(?:internal appeal|external review|adverse benefit determination|appeal rights)\b",
    re.IGNORECASE,
)
PA_UTPCPL_RE = re.compile(
    r"\b(?:utpcpl|unfair trade practice|deceptive billing|misleading billing)\b",
    re.IGNORECASE,
)

_PLACEHOLDER_RE = re.compile(
    r"^(?:other|n/?a|none|unknown|misc|miscellaneous|see remarks|not specified)[\s\W]*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class StatutoryCitation:
    citation_id: str
    jurisdiction: str  # FEDERAL | PA
    code_cite: str
    title: str
    effective_date: date | None = None
    expiration_date: date | None = None
    trigger_conditions: tuple[str, ...] = ()
    patient_remedy: str = ""

    def is_active_on(self, service_date: date | None) -> bool:
        if service_date is None:
            return True
        if self.effective_date and service_date < self.effective_date:
            return False
        if self.expiration_date and service_date > self.expiration_date:
            return False
        return True


def _c(
    citation_id: str,
    jurisdiction: str,
    code_cite: str,
    title: str,
    trigger_conditions: tuple[str, ...],
    patient_remedy: str,
    effective_date: date | None = None,
    expiration_date: date | None = None,
) -> StatutoryCitation:
    return StatutoryCitation(
        citation_id=citation_id,
        jurisdiction=jurisdiction,
        code_cite=code_cite,
        title=title,
        effective_date=effective_date,
        expiration_date=expiration_date,
        trigger_conditions=trigger_conditions,
        patient_remedy=patient_remedy,
    )


# Version-pinned, stdlib-only registry. Dates are effective-date gates; None means no known gate in this registry.
STATUTORY_REGISTRY_ENTRIES: tuple[StatutoryCitation, ...] = (
    _c(
        "FED-NSA-EMERGENCY-OON",
        "FEDERAL",
        "45 CFR § 149.110 / 45 CFR § 149.120 (No Surprises Act)",
        "Emergency/OON cost-sharing and balance-billing protections",
        ("out_of_network_emergency", "oon_in_network_facility", "nsa_balance_billing"),
        "Balance-billing prohibited; recalculate to in-network cost-sharing/QPA-based patient amount; appeal/IDR as applicable.",
        effective_date=date(2022, 1, 1),
    ),
    _c(
        "FED-NSA-GFE-PPDR",
        "FEDERAL",
        "45 CFR § 149.610 / 45 CFR § 149.620",
        "Good Faith Estimate / Patient-Provider Dispute Resolution",
        ("gfe_over_400",),
        "PPDR eligibility when uninsured/self-pay billed amount exceeds GFE by >= $400.",
        effective_date=date(2022, 1, 1),
    ),
    _c(
        "FED-NSA-IDR",
        "FEDERAL",
        "45 CFR § 149.510",
        "Independent Dispute Resolution",
        ("nsa_idr", "nsa_balance_billing"),
        "30-business-day open negotiation then Federal IDR timeline metadata applies.",
        effective_date=date(2022, 1, 1),
    ),
    _c(
        "PA-SB1071-COINSURANCE",
        "PA",
        "PA SB 1071 (Act 146 / Outpatient Cost-Sharing Protections)",
        "Outpatient post-deductible coinsurance cap",
        ("pa_outpatient_coinsurance_cap", "carc_2"),
        "Flag coinsurance cap excess and compute capped patient liability.",
        effective_date=date(2024, 1, 1),
    ),
    _c(
        "PA-ACT252-DISCLOSURE",
        "PA",
        "Pa. Act 252-2023 (Health Care Cost Transparency / Balance Billing Disclosures)",
        "Surprise billing/network disclosure protections",
        ("pa_disclosure_deficiency", "pa_surprise_bill", "nsa_balance_billing"),
        "Flag disclosure deficiency/prohibited surprise bill; request written disclosure and corrected bill.",
        effective_date=date(2024, 1, 1),
    ),
    _c(
        "PA-FCEUA",
        "PA",
        "PA FCEUA (73 P.S. § 2270.4) / PA UTPCPL (73 P.S. § 201-2)",
        "Unfair collection/debt practices during active dispute or improper billing",
        ("improper_collection", "active_dispute"),
        "Dispute/hold notice; consumer-protection complaint/remedy as applicable.",
        effective_date=date(1978, 3, 28),
    ),
    _c(
        "PA-SOL-5525",
        "PA",
        "42 Pa.C.S. § 5525(a)",
        "Contract/statute of limitations for debt collection",
        ("time_barred_debt",),
        "Time-barred debt defense; request validation and cease collection on stale claim.",
        effective_date=date(1982, 2, 18),
    ),
    _c(
        "FED-IRC-501R",
        "FEDERAL",
        "IRC § 501(r) (26 U.S.C. § 501(r)(4)-(6))",
        "Nonprofit hospital FAP/AGB/ECA requirements",
        ("501r_fap_ecA", "501r_agb"),
        "FAP screening/AGB limit required before ECAs; suspend ECAs and request FAP review.",
        effective_date=date(2015, 1, 1),
    ),
    _c(
        "FED-ERISA-EOB-NOTICE",
        "FEDERAL",
        "29 CFR § 2560.503-1 / 45 CFR § 147.136",
        "Adverse benefit determination / EOB notice requirements",
        ("missing_denial_reason", "zero_paid_no_denial"),
        "Request written denial reason, codes, and appeal rights notice.",
        effective_date=date(2002, 7, 1),
    ),
    _c(
        "NSA_149_130",
        "FEDERAL",
        "45 CFR § 149.130",
        "Air ambulance balance-billing prohibitions and patient cost-sharing limits",
        ("air_ambulance", "nsa_balance_billing"),
        "Air-ambulance OON balance billing prohibited; limit patient cost-sharing to in-network level.",
        effective_date=date(2022, 1, 1),
    ),
    _c(
        "NSA_149_410_420",
        "FEDERAL",
        "45 CFR § 149.410 / 45 CFR § 149.420",
        "Notice and consent rules and statutory exceptions",
        ("notice_and_consent", "nsa_balance_billing"),
        "Verify valid notice/consent exception applies; otherwise NSA balance-billing protections remain.",
        effective_date=date(2022, 1, 1),
    ),
    _c(
        "ACA_TRANSPARENCY_147_210",
        "FEDERAL",
        "45 CFR § 147.210 / 45 CFR § 147.211",
        "Transparency in coverage and cost-sharing disclosure requirements",
        ("price_transparency", "nsa_balance_billing"),
        "Request machine-readable/required cost-sharing disclosures and contest unsupported OON charges.",
        effective_date=date(2022, 7, 1),
    ),
    _c(
        "HOSPITAL_PRICE_180",
        "FEDERAL",
        "45 CFR Part 180",
        "Hospital price transparency standard-charge requirements",
        ("hospital_price_transparency", "price_transparency"),
        "Request standard-charge/machine-readable pricing and compare billed/chargemaster amounts.",
        effective_date=date(2021, 1, 1),
    ),
    _c(
        "ACA_INTERNAL_APPEAL_147_136",
        "FEDERAL",
        "45 CFR § 147.136",
        "Internal claims and appeals plus external review rights",
        ("internal_appeal", "external_review", "missing_denial_reason"),
        "Use internal appeal/external review rights; request full adverse determination notice.",
        effective_date=date(2010, 9, 23),
    ),
    _c(
        "FDCPA_REG_F_1006",
        "FEDERAL",
        "15 U.S.C. § 1692 / 12 CFR Part 1006",
        "FDCPA/Regulation F debt collection validation and misrepresentation boundaries",
        ("fdcpa_collection", "improper_collection"),
        "Request debt validation; dispute misrepresentation/harassment; preserve collection-violation record.",
        effective_date=date(2021, 11, 30),
    ),
    _c(
        "PA_UTPCPL_73_PS_201",
        "PA",
        "73 P.S. § 201-2 / § 201-3 (UTPCPL)",
        "Unfair Trade Practices and Consumer Protection Law",
        ("deceptive_billing", "pa_utpcpl"),
        "Document deceptive/misleading billing representations and pursue UTPCPL remedy/complaint.",
        effective_date=date(1968, 12, 17),
    ),
    _c(
        "PA_FCEUA_73_PS_2270",
        "PA",
        "73 P.S. § 2270.4 (FCEUA)",
        "Fair Credit Extension Uniformity Act prohibited debt-collection practices",
        ("improper_collection", "fdcpa_collection"),
        "Dispute unlawful collection conduct; cite PA FCEUA protections in written notice.",
        effective_date=date(2000, 6, 27),
    ),
    _c(
        "PA_SOL_42_PACS_5525",
        "PA",
        "42 Pa.C.S. § 5525(a)",
        "Four-year statute of limitations for contract-based medical debt claims",
        ("time_barred_debt",),
        "Assert SOL defense for time-barred debt; request validation and cease stale collection.",
        effective_date=date(1982, 2, 18),
    ),
    _c(
        "PA_ACCIDENT_HEALTH_40_PS",
        "PA",
        "40 P.S. (PA Accident and Health / Insurance Department oversight)",
        "Pennsylvania accident and health claims/rate-filing oversight reference",
        ("pa_regulated_plan", "rate_filing_dispute"),
        "Request PA-regulated plan/rate-filing support; escalate to PID complaint channel when appropriate.",
        effective_date=None,
    ),
)

_CITATIONS_BY_ID: dict[str, StatutoryCitation] = {c.citation_id: c for c in STATUTORY_REGISTRY_ENTRIES}
# Dict view expected by compatibility consumers.
STATUTORY_REGISTRY: dict[str, StatutoryCitation] = dict(_CITATIONS_BY_ID)

# CARC/rule trigger -> citation IDs (additive mapping).
_TRIGGER_TO_CITATIONS: dict[str, tuple[str, ...]] = {
    "nsa_balance_billing": ("FED-NSA-EMERGENCY-OON", "FED-NSA-IDR", "PA-ACT252-DISCLOSURE", "NSA_149_130", "NSA_149_410_420"),
    "nsa_network_unknown": ("FED-NSA-EMERGENCY-OON", "NSA_149_130"),
    "gfe_over_400": ("FED-NSA-GFE-PPDR",),
    "nsa_idr": ("FED-NSA-IDR",),
    "pa_outpatient_coinsurance_cap": ("PA-SB1071-COINSURANCE",),
    "pa_disclosure_deficiency": ("PA-ACT252-DISCLOSURE",),
    "improper_collection": ("PA-FCEUA", "PA_FCEUA_73_PS_2270", "FDCPA_REG_F_1006"),
    "time_barred_debt": ("PA-SOL-5525", "PA_SOL_42_PACS_5525"),
    "501r_fap_eca": ("FED-IRC-501R",),
    "zero_paid_no_denial": ("FED-ERISA-EOB-NOTICE", "ACA_INTERNAL_APPEAL_147_136"),
    "missing_denial_reason": ("FED-ERISA-EOB-NOTICE", "ACA_INTERNAL_APPEAL_147_136"),
    "carc_45": ("FED-NSA-EMERGENCY-OON", "PA-ACT252-DISCLOSURE", "NSA_149_130"),
    "carc_1": ("FED-NSA-EMERGENCY-OON", "PA-SB1071-COINSURANCE"),
    "carc_2": ("FED-NSA-EMERGENCY-OON", "PA-SB1071-COINSURANCE"),
    "carc_3": ("FED-NSA-EMERGENCY-OON",),
    "carc_96": ("FED-ERISA-EOB-NOTICE", "ACA_INTERNAL_APPEAL_147_136"),
    "carc_97": ("FED-ERISA-EOB-NOTICE", "ACA_INTERNAL_APPEAL_147_136"),
    "carc_204": ("FED-ERISA-EOB-NOTICE", "ACA_INTERNAL_APPEAL_147_136"),
    "carc_16": ("FED-ERISA-EOB-NOTICE", "ACA_INTERNAL_APPEAL_147_136"),
    "carc_18": ("FED-ERISA-EOB-NOTICE", "ACA_INTERNAL_APPEAL_147_136"),
    "carc_27": ("FED-ERISA-EOB-NOTICE", "ACA_INTERNAL_APPEAL_147_136"),
    # Additive triggers for expanded statutory set
    "air_ambulance": ("NSA_149_130",),
    "notice_and_consent": ("NSA_149_410_420",),
    "price_transparency": ("ACA_TRANSPARENCY_147_210", "HOSPITAL_PRICE_180"),
    "hospital_price_transparency": ("HOSPITAL_PRICE_180",),
    "internal_appeal": ("ACA_INTERNAL_APPEAL_147_136", "FED-ERISA-EOB-NOTICE"),
    "external_review": ("ACA_INTERNAL_APPEAL_147_136",),
    "fdcpa_collection": ("FDCPA_REG_F_1006", "PA_FCEUA_73_PS_2270"),
    "deceptive_billing": ("PA_UTPCPL_73_PS_201",),
    "pa_utpcpl": ("PA_UTPCPL_73_PS_201",),
    "pa_regulated_plan": ("PA_ACCIDENT_HEALTH_40_PS",),
    "rate_filing_dispute": ("PA_ACCIDENT_HEALTH_40_PS",),
}


def _is_effective(c: StatutoryCitation, service_date: date | None) -> bool:
    if service_date is None:
        return True
    if c.effective_date and service_date < c.effective_date:
        return False
    if c.expiration_date and service_date > c.expiration_date:
        return False
    return True


def lookup_statutory_citations(
    triggers: Iterable[str],
    *,
    service_date: date | None = None,
) -> list[dict[str, Any]]:
    """Return deterministic, effective-date-filtered citation dicts for triggers."""
    ids: list[str] = []
    seen: set[str] = set()
    for trigger in triggers:
        key = str(trigger).strip().lower()
        for cid in _TRIGGER_TO_CITATIONS.get(key, ()):
            if cid in seen:
                continue
            seen.add(cid)
            ids.append(cid)
    out: list[dict[str, Any]] = []
    for cid in ids:
        c = _CITATIONS_BY_ID.get(cid)
        if c is None or not _is_effective(c, service_date):
            continue
        out.append({
            "citation_id": c.citation_id,
            "jurisdiction": c.jurisdiction,
            "code_cite": c.code_cite,
            "title": c.title,
            "effective_date": c.effective_date.isoformat() if c.effective_date else None,
            "expiration_date": c.expiration_date.isoformat() if c.expiration_date else None,
            "patient_remedy": c.patient_remedy,
        })
    return out


def _normalize_text(value: str) -> str:
    return " ".join(str(value or "").split()).strip()


def _financial_guardrail_findings(record: ClaimRecord, *, service_date: date | None) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    billed = money(record.billed_amount)
    paid = money(record.paid_amount)
    allowed = money(record.allowed_amount) if record.allowed_amount is not None else None

    if billed < Decimal("0.00") or paid < Decimal("0.00") or (allowed is not None and allowed < Decimal("0.00")):
        findings.append(_with_citations({
            "rule_id": "CARC-FINANCIAL-NEGATIVE-AMOUNT",
            "citation": "EOB adjustment reconciliation",
            "severity": "HIGH",
            "message": "Negative monetary amount detected in claim/EOB fields.",
            "category": "FINANCIAL_INTEGRITY",
        }, ["missing_denial_reason"], service_date))
        return findings

    if allowed is not None:
        if paid > allowed:
            findings.append(_with_citations({
                "rule_id": "CARC-FINANCIAL-PAID-EXCEEDS-ALLOWED",
                "citation": "EOB adjustment reconciliation",
                "severity": "HIGH",
                "message": f"Paid amount {paid} exceeds allowed amount {allowed}.",
                "category": "FINANCIAL_INTEGRITY",
            }, ["missing_denial_reason"], service_date))
        if allowed > billed:
            findings.append(_with_citations({
                "rule_id": "CARC-FINANCIAL-ALLOWED-EXCEEDS-BILLED",
                "citation": "EOB adjustment reconciliation",
                "severity": "HIGH",
                "message": f"Allowed amount {allowed} exceeds billed amount {billed}.",
                "category": "FINANCIAL_INTEGRITY",
            }, ["missing_denial_reason"], service_date))
        if allowed > Decimal("0.00") and paid == Decimal("0.00"):
            has_denial_code = any(str(c).strip() not in {"", "0"} for c in (record.carc_codes or ()))
            reason = _normalize_text(record.denial_reason_text)
            has_reason = bool(reason and not _PLACEHOLDER_RE.fullmatch(reason))
            if not has_denial_code and not has_reason:
                findings.append(_with_citations({
                    "rule_id": "CARC-ZERO-PAID-NO-DENIAL",
                    "citation": "EOB adjustment reconciliation",
                    "severity": "MEDIUM",
                    "message": "Allowed amount is > 0 but paid is $0.00 with no formal denial code/reason.",
                    "category": "FINANCIAL_INTEGRITY",
                }, ["zero_paid_no_denial"], service_date))
    return findings


def _with_citations(finding: dict[str, Any], triggers: list[str], service_date: date | None) -> dict[str, Any]:
    finding["statutory_citations"] = lookup_statutory_citations(triggers, service_date=service_date)
    finding.setdefault("rules_version", RULES_VERSION)
    return finding


def _triggers_for_finding(rule_id: str, carc_code: str | None = None) -> list[str]:
    triggers: list[str] = []
    rid = (rule_id or "").upper()
    if "NSA" in rid or "BALANCE-BILLING" in rid:
        triggers.append("nsa_balance_billing")
    if "NETWORK-UNKNOWN" in rid:
        triggers.append("nsa_network_unknown")
    if "GFE" in rid or "PPDR" in rid:
        triggers.append("gfe_over_400")
    if "COINSURANCE" in rid or "SB1071" in rid:
        triggers.append("pa_outpatient_coinsurance_cap")
    if "ZERO-PAID" in rid:
        triggers.append("zero_paid_no_denial")
    if "501R" in rid or "FAP" in rid or "ECA" in rid:
        triggers.append("501r_fap_eca")
    if carc_code:
        triggers.append(f"carc_{str(carc_code).strip().lower()}")
    # de-dupe preserve order
    out: list[str] = []
    seen: set[str] = set()
    for t in triggers:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def _violation_to_finding(v: AuditViolation, *, category: str = "CARC", service_date: date | None = None, carc_code: str | None = None) -> dict[str, Any]:
    finding = {
        "rule_id": v.rule_id,
        "citation": v.citation,
        "severity": v.severity,
        "message": v.message,
        "category": category,
    }
    return _with_citations(finding, _triggers_for_finding(v.rule_id, carc_code), service_date)


def _adjustments_from_record(record: ClaimRecord) -> list[CarcAdjustment]:
    out: list[CarcAdjustment] = []
    for item in (record.carc_adjustments or ()):  # already-normalized objects
        if isinstance(item, CarcAdjustment):
            out.append(item)
        elif isinstance(item, dict):
            try:
                out.append(CarcAdjustment(
                    code=str(item.get("code", "")),
                    amount=money(item.get("amount", "0.00")),
                    group_code=str(item.get("group_code", "CO")),
                    reason=str(item.get("reason", "")),
                    line_index=int(item.get("line_index", 1) or 1),
                ))
            except Exception:
                continue
    if not out:
        for idx, code in enumerate(record.carc_codes or (), start=1):
            code_s = str(code).strip().upper()
            if not code_s:
                continue
            try:
                out.append(CarcAdjustment(code=code_s, amount=Decimal("0.00"), group_code="CO", line_index=idx))
            except Exception:
                continue
    return out





def _normalize_carc_code(raw):
    cleaned = str(raw or "").strip()
    if not cleaned:
        return ""
    stripped = cleaned.lstrip("0")
    return stripped or "0"




ALLOWED_SEVERITIES = frozenset({"PASS", "POTENTIAL_AUDIT", "CRITICAL_OVERCHARGE", "INFO", "MEDIUM", "HIGH", "CRITICAL"})
CARC_CODE_RE = re.compile(r"^[0-9]{1,4}$")
MAX_CITATION_LEN = 80
CITATION_ALLOWED_RE = re.compile(r"^[A-Za-z0-9§.\-_/() ]+$")
MAX_RUN_ID_LEN = 64
RUN_ID_ALLOWED_RE = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")


def validate_hud_query_params(args):
    """Validate severity/carc/citation/run_id query params. Returns (normalized, errors)."""
    errors = []
    raw_severity = str(args.get("severity", "")).strip()
    raw_carc = str(args.get("carc", "")).strip()
    raw_citation = str(args.get("citation", "")).strip()
    raw_run_id = str(args.get("run_id", "")).strip()
    normalized_severity = ""
    if raw_severity:
        candidate = raw_severity.upper()
        if candidate not in ALLOWED_SEVERITIES:
            errors.append({"field": "severity", "reason": "must be one of PASS, POTENTIAL_AUDIT, CRITICAL_OVERCHARGE"})
        else:
            normalized_severity = candidate
    normalized_carc = ""
    if raw_carc:
        if not CARC_CODE_RE.match(raw_carc):
            errors.append({"field": "carc", "reason": "must contain 1 to 4 ASCII digits"})
        else:
            normalized_carc = _normalize_carc_code(raw_carc)
    normalized_citation = ""
    if raw_citation:
        if len(raw_citation) > MAX_CITATION_LEN:
            errors.append({"field": "citation", "reason": f"must be at most {MAX_CITATION_LEN} characters"})
        elif not CITATION_ALLOWED_RE.match(raw_citation):
            errors.append({"field": "citation", "reason": "contains unsupported characters"})
        else:
            normalized_citation = raw_citation
    normalized_run_id = ""
    if raw_run_id:
        if len(raw_run_id) > MAX_RUN_ID_LEN:
            errors.append({"field": "run_id", "reason": f"must be at most {MAX_RUN_ID_LEN} characters"})
        elif not RUN_ID_ALLOWED_RE.match(raw_run_id):
            errors.append({"field": "run_id", "reason": "must match ^[A-Za-z0-9._:-]{1,64}$"})
        else:
            normalized_run_id = raw_run_id
    if errors:
        return None, errors
    return {
        "severity": normalized_severity,
        "carc": normalized_carc,
        "citation": normalized_citation,
        "run_id": normalized_run_id,
    }, []


def validate_carc_query_params(args):
    """Backward-compatible alias (severity/carc/citation only)."""
    normalized, errors = validate_hud_query_params(args)
    if errors or normalized is None:
        # keep old field shape by filtering only relevant errors? no, return as-is
        return None, errors
    return {k: normalized[k] for k in ("severity", "carc", "citation")}, []

def sanitize_records_for_json_api(records):
    """Build strict non-PII JSON objects from filtered projected HUD records."""
    sanitized = []
    for rec in records:
        clean_findings = []
        for finding in rec.get("findings") or []:
            clean_findings.append({
                "rule_id": str(finding.get("rule_id", "")),
                "carc_code": finding.get("carc_code"),
                "severity": str(finding.get("severity", "")),
                "summary": str(finding.get("summary", "")),
                "flags": [str(flag) for flag in (finding.get("flags") or [])],
            })
        clean_citations = []
        for cite in rec.get("citations") or []:
            clean_citations.append({
                "jurisdiction": str(cite.get("jurisdiction", "")),
                "code_cite": str(cite.get("code_cite", "")),
                "patient_remedy": str(cite.get("patient_remedy", "")),
            })
        sanitized.append({
            "record_hash": str(rec.get("record_hash", "")),
            "claim_id": str(rec.get("claim_id", "")),
            "ra_code": str(rec.get("ra_code", "")),
            "risk_flag": str(rec.get("risk_flag", "")),
            "variance_pct": str(rec.get("variance_pct", "")),
            "rules_version": str(rec.get("rules_version", "")),
            "finding_count": len(clean_findings),
            "findings": clean_findings,
            "citations": clean_citations,
        })
    return sanitized

def _record_run_ids(rec):
    runs = []
    seen = set()
    raw_history = rec.get("audit_run_history")
    if isinstance(raw_history, list):
        for item in raw_history:
            run_val = str(item or "").strip()
            if run_val and run_val not in seen:
                seen.add(run_val); runs.append(run_val)
    single_run = str(rec.get("audit_run_id", "")).strip()
    if single_run and single_run not in seen:
        seen.add(single_run); runs.append(single_run)
    return runs


def filter_projected_hud_records(records, *, severity="", carc_code="", citation="", run_id=""):
    """Filter projected non-PII records by severity, CARC code, citation, and/or run_id."""
    from collections import Counter
    sev_filter = str(severity or "").strip().upper()
    code_filter = _normalize_carc_code(carc_code)
    cite_filter = str(citation or "").strip().lower()
    run_filter = str(run_id or "").strip()

    severity_counts = Counter()
    carc_counts = Counter()
    citation_counts = Counter()
    filtered_records = []

    for rec in records:
        rec_runs = _record_run_ids(rec)
        if run_filter and run_filter not in rec_runs:
            continue
        rec_findings = rec.get("findings") or []
        rec_citations = rec.get("citations") or []
        matching_findings = []
        for finding in rec_findings:
            f_sev = str(finding.get("severity", "")).upper()
            f_code = _normalize_carc_code(finding.get("carc_code"))
            if sev_filter and f_sev != sev_filter:
                continue
            if code_filter and f_code != code_filter:
                continue
            if cite_filter:
                finding_cites = finding.get("citations") or finding.get("statutory_citations") or rec_citations
                cite_hit = any(
                    cite_filter in str(c.get("code_cite", "")).lower()
                    or cite_filter in str(c.get("citation_id", "")).lower()
                    for c in finding_cites
                )
                if not cite_hit:
                    continue
            matching_findings.append(finding)

        if (sev_filter or code_filter or cite_filter) and not matching_findings:
            continue

        active_findings = matching_findings if (sev_filter or code_filter or cite_filter) else list(rec_findings)
        active_cites = []
        seen_cites = set()
        for finding in active_findings:
            severity_counts[str(finding.get("severity", "UNKNOWN"))] += 1
            norm_code = _normalize_carc_code(finding.get("carc_code"))
            if norm_code:
                carc_counts[norm_code] += 1
        for cite in rec_citations:
            code_cite = str(cite.get("code_cite", "")).strip()
            cite_id = str(cite.get("citation_id", "")).strip()
            if cite_filter and cite_filter not in code_cite.lower() and cite_filter not in cite_id.lower():
                continue
            if code_cite and code_cite not in seen_cites:
                seen_cites.add(code_cite)
                citation_counts[code_cite] += 1
                active_cites.append(dict(cite))
        updated = dict(rec)
        updated["audit_run_history"] = rec_runs
        updated["audit_run_count"] = len(rec_runs)
        updated["audit_run_id"] = rec_runs[-1] if rec_runs else str(rec.get("audit_run_id", "")).strip()
        updated["findings"] = active_findings
        updated["finding_count"] = len(active_findings)
        updated["citations"] = active_cites
        filtered_records.append(updated)

    return {
        "total_records": len(filtered_records),
        "severity_counts": dict(severity_counts),
        "top_carcs": carc_counts.most_common(10),
        "top_citations": citation_counts.most_common(10),
    }, filtered_records

def project_safe_hud_records(ledger_rows):
    """Project non-PII fields and CARC/citation summaries from JSONL ledger rows."""
    from collections import Counter
    severity_counts = Counter()
    carc_counts = Counter()
    citation_counts = Counter()
    projected_rows = []
    for row in ledger_rows:
        findings = row.get("carc_findings") or []
        row_citations = []
        seen_cites = set()
        for finding in findings:
            sev = str(finding.get("severity", "UNKNOWN"))
            severity_counts[sev] += 1
            code = finding.get("carc_code")
            if code:
                carc_counts[str(code)] += 1
            for cite in (finding.get("statutory_citations") or finding.get("citations") or []):
                code_cite = str(cite.get("code_cite", "")).strip()
                jurisdiction = str(cite.get("jurisdiction", "")).strip()
                remedy = str(cite.get("patient_remedy", "")).strip()
                if code_cite and code_cite not in seen_cites:
                    seen_cites.add(code_cite)
                    citation_counts[code_cite] += 1
                    row_citations.append({"jurisdiction": jurisdiction, "code_cite": code_cite, "patient_remedy": remedy})
        projected_rows.append({
            "record_hash": str(row.get("record_hash", "")),
            "claim_id": str(row.get("claim_id", "")),
            "scrubbed_patient_id": str(row.get("scrubbed_patient_id", "")),
            "ra_code": str(row.get("ra_code", "")),
            "risk_flag": str(row.get("risk_flag", "")),
            "variance_pct": str(row.get("variance_pct", "")),
            "rules_version": str(row.get("rules_version", "")),
            "finding_count": len(findings),
            "citations": row_citations,
            "findings": [{
                "rule_id": str(f.get("rule_id", "")),
                "carc_code": f.get("carc_code"),
                "severity": str(f.get("severity", "")),
                "summary": str(f.get("summary", f.get("message", ""))),
                "flags": [str(fl) for fl in (f.get("flags") or [])],
            } for f in findings],
        })
    summary = {
        "total_records": len(projected_rows),
        "severity_counts": dict(severity_counts),
        "top_carcs": carc_counts.most_common(10),
        "top_citations": citation_counts.most_common(10),
    }
    return summary, projected_rows

def evaluate_record_carc_findings(record: ClaimRecord) -> list[dict[str, Any]]:
    """Evaluate CARC/financial guardrails for a ClaimRecord (additive, non-mutating)."""
    service_date = getattr(record, "service_date", None)
    findings: list[dict[str, Any]] = _financial_guardrail_findings(record, service_date=service_date)

    reason = _normalize_text(record.denial_reason_text)
    if reason and _PLACEHOLDER_RE.fullmatch(reason):
        findings.append(_with_citations({
            "rule_id": "CARC-PLACEHOLDER-DENIAL-REASON",
            "citation": "EOB adjustment reconciliation",
            "severity": "LOW",
            "message": f"Denial reason text is a placeholder ('{reason}').",
            "category": "DATA_QUALITY",
        }, ["missing_denial_reason"], service_date))

    adjustments = _adjustments_from_record(record)
    if not adjustments:
        # still attach citations for standalone codes
        for code in (record.carc_codes or ()):
            code_s = str(code).strip().lower()
            if not code_s:
                continue
            # no synthetic finding, but codes may be relevant for downstream; keep no-op
        return findings

    nsa_protected = (
        record.network_status == NetworkStatus.OUT_OF_NETWORK
        and (record.is_emergency_service or record.at_in_network_facility)
    )
    nsa_network_unknown = (
        record.network_status == NetworkStatus.UNKNOWN
        and (record.is_emergency_service or record.at_in_network_facility)
    )
    result = audit_carc_adjustments(
        adjustments,
        allowed_amount=money(record.allowed_amount) if record.allowed_amount is not None else None,
        nsa_protected=nsa_protected,
        nsa_network_unknown=nsa_network_unknown,
    )
    for v in result.violations:
        # try to extract CARC code from citation/message
        code = None
        m = re.search(r"\bCARC\s+([A-Z0-9]+)\b", f"{v.citation} {v.message}")
        if m:
            code = m.group(1)
        findings.append(_violation_to_finding(v, category="CARC_VIOLATION", service_date=service_date, carc_code=code))
    for v in result.warnings:
        code = None
        m = re.search(r"\bCARC\s+([A-Z0-9]+)\b", f"{v.citation} {v.message}")
        if m:
            code = m.group(1)
        findings.append(_violation_to_finding(v, category="CARC_WARNING", service_date=service_date, carc_code=code))
    return findings


# --- Compatibility API (evaluate_carc_rules / CarcRuleSpec / CarcFinding) ---

from dataclasses import dataclass as _dataclass, field as _field
from typing import Final as _Final, Iterable as _Iterable, Sequence as _Sequence
from decimal import InvalidOperation as _InvalidOperation

@_dataclass(frozen=True)
class CarcRuleSpec:
    carc_code: str
    category: str
    summary: str
    default_severity: str
    citation_ids: tuple[str, ...]
    requires_provider_action: bool = False
    requires_ncci_check: bool = False
    requires_fmv_check: bool = False


@_dataclass(frozen=True)
class CarcFinding:
    rule_id: str
    carc_code: str | None
    severity: str
    summary: str
    rationale_note: str
    rules_version: str = RULES_VERSION
    citations: tuple[StatutoryCitation, ...] = _field(default_factory=tuple)
    flags: tuple[str, ...] = _field(default_factory=tuple)


CARC_RULE_MAP: dict[str, CarcRuleSpec] = {
    "1": CarcRuleSpec("1", "PATIENT_COST_SHARE", "Deductible amount applied to claim", "PASS", ("FED-NSA-EMERGENCY-OON", "PA-SB1071-COINSURANCE")),
    "2": CarcRuleSpec("2", "PATIENT_COST_SHARE", "Coinsurance amount applied to claim", "POTENTIAL_AUDIT", ("FED-NSA-EMERGENCY-OON", "FED-NSA-EMERGENCY-OON", "PA-SB1071-COINSURANCE", "PA-ACT252-DISCLOSURE")),
    "3": CarcRuleSpec("3", "PATIENT_COST_SHARE", "Copayment amount applied to claim", "PASS", ("FED-NSA-EMERGENCY-OON", "PA-SB1071-COINSURANCE")),
    "16": CarcRuleSpec("16", "ADMIN_DENIAL", "Claim/service lacks information or has submission/billing error", "POTENTIAL_AUDIT", ("FED-ERISA-EOB-NOTICE", "PA-FCEUA"), requires_provider_action=True),
    "18": CarcRuleSpec("18", "DUPLICATE_CLAIM", "Exact duplicate claim/service", "POTENTIAL_AUDIT", ("FED-ERISA-EOB-NOTICE", "PA-FCEUA"), requires_provider_action=True),
    "27": CarcRuleSpec("27", "COVERAGE_TERMINATION", "Expenses incurred after coverage terminated", "POTENTIAL_AUDIT", ("FED-ERISA-EOB-NOTICE",), requires_provider_action=True),
    "45": CarcRuleSpec("45", "FEE_SCHEDULE_ADJUSTMENT", "Charge exceeds fee schedule, maximum allowable, or contracted/legislated rate", "POTENTIAL_AUDIT", ("FED-NSA-EMERGENCY-OON", "FED-NSA-IDR", "PA-ACT252-DISCLOSURE"), requires_fmv_check=True),
    "96": CarcRuleSpec("96", "NON_COVERED_SERVICE", "Non-covered charge(s)", "POTENTIAL_AUDIT", ("FED-ERISA-EOB-NOTICE", "PA-ACT252-DISCLOSURE", "FED-IRC-501R"), requires_ncci_check=True),
    "97": CarcRuleSpec("97", "BUNDLING_EDIT", "Payment adjusted because charge is included in allowance for another service", "POTENTIAL_AUDIT", ("FED-ERISA-EOB-NOTICE", "PA-ACT252-DISCLOSURE"), requires_ncci_check=True),
    "204": CarcRuleSpec("204", "PLAN_EXCLUSION", "This service/equipment/drug is not covered under the patient's current benefit plan", "POTENTIAL_AUDIT", ("FED-ERISA-EOB-NOTICE", "FED-IRC-501R")),
}


def _to_decimal_compat(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    try:
        parsed = Decimal(str(value).strip())
    except Exception:
        return None
    return parsed if parsed.is_finite() else None


def _resolve_citations_compat(citation_ids, service_date):
    seen = set()
    resolved = []
    for cid in citation_ids:
        if cid in seen:
            continue
        seen.add(cid)
        entry = _CITATIONS_BY_ID.get(cid)
        if entry is not None and _is_effective(entry, service_date):
            resolved.append(entry)
    return tuple(resolved)


def evaluate_carc_rules(
    carc_codes=(),
    rationale_text="",
    *,
    service_date=None,
    billed_amount=None,
    allowed_amount=None,
    paid_amount=None,
    gfe_amount=None,
    coinsurance_rate=None,
):
    findings = []
    text = (rationale_text or "").strip()
    billed = _to_decimal_compat(billed_amount)
    allowed = _to_decimal_compat(allowed_amount)
    paid = _to_decimal_compat(paid_amount)
    gfe = _to_decimal_compat(gfe_amount)
    coin_rate = _to_decimal_compat(coinsurance_rate)

    normalized_codes = []
    for raw in carc_codes:
        code = str(raw or "").strip().lstrip("0") or ("0" if str(raw or "").strip() else "")
        if code and code not in normalized_codes:
            normalized_codes.append(code)

    if any(amt is not None and amt < Decimal("0") for amt in (billed, allowed, paid, gfe, coin_rate)):
        findings.append(CarcFinding("FIN_NEGATIVE_AMOUNT", None, "CRITICAL_OVERCHARGE", "Negative monetary or rate value detected on claim line", "Claim contains negative dollar or rate fields requiring input verification.", RULES_VERSION, _resolve_citations_compat(("FED-ERISA-EOB-NOTICE",), service_date), ("INVALID_FINANCIAL_BOUNDS",)))
    if allowed is not None and paid is not None and paid > allowed:
        findings.append(CarcFinding("FIN_PAID_EXCEEDS_ALLOWED", None, "CRITICAL_OVERCHARGE", "Paid amount exceeds allowed amount", "Observed paid amount is greater than allowed amount.", RULES_VERSION, _resolve_citations_compat(("FED-ERISA-EOB-NOTICE",), service_date), ("FINANCIAL_ORDER_VIOLATION",)))
    if billed is not None and allowed is not None and allowed > billed:
        findings.append(CarcFinding("FIN_ALLOWED_EXCEEDS_BILLED", None, "POTENTIAL_AUDIT", "Allowed amount exceeds billed charge", "Observed allowed amount is greater than billed amount.", RULES_VERSION, _resolve_citations_compat(("FED-ERISA-EOB-NOTICE",), service_date), ("FINANCIAL_ORDER_VIOLATION",)))
    if text and _PLACEHOLDER_RE.fullmatch(text):
        findings.append(CarcFinding("PLACEHOLDER_DENIAL_TEXT", None, "POTENTIAL_AUDIT", "Vague or placeholder adjustment rationale text", "Adjustment rationale uses generic placeholder phrasing instead of a specific reason.", RULES_VERSION, _resolve_citations_compat(("FED-ERISA-EOB-NOTICE",), service_date), ("PLACEHOLDER_RATIONALE",)))
    if allowed is not None and allowed > Decimal("0") and paid == Decimal("0") and not normalized_codes:
        findings.append(CarcFinding("ZERO_PAID_MISSING_CARC", None, "POTENTIAL_AUDIT", "Positive allowed amount with zero paid and no CARC code", "Allowed amount is greater than zero with zero payment and no CARC code supplied.", RULES_VERSION, _resolve_citations_compat(("FED-ERISA-EOB-NOTICE",), service_date), ("MISSING_CARC_ZERO_PAY",)))
    if billed is not None and gfe is not None and (billed - gfe) >= GFE_PPDR_THRESHOLD_USD:
        findings.append(CarcFinding("NSA_GFE_PPDR_EXCEEDED", None, "CRITICAL_OVERCHARGE", "Billed amount exceeds Good Faith Estimate by $400.00 or more", "Difference between billed charge and GFE meets or exceeds the $400.00 PPDR threshold.", RULES_VERSION, _resolve_citations_compat(("FED-NSA-GFE-PPDR",), service_date), ("PPDR_ELIGIBLE",)))
    if coin_rate is not None and coin_rate > PA_SB1071_MAX_COINSURANCE:
        findings.append(CarcFinding("PA_SB1071_COIN_CAP", "2" if "2" in normalized_codes else None, "CRITICAL_OVERCHARGE", "Coinsurance rate exceeds 20% PA SB 1071 reference threshold", "Coinsurance rate exceeds 0.20 (20%) threshold under PA SB 1071 review.", RULES_VERSION, _resolve_citations_compat(("PA-SB1071-COINSURANCE",), service_date), ("PA_COIN_CAP_EXCEEDED",)))

    for code in normalized_codes:
        spec = CARC_RULE_MAP.get(code)
        if spec is None:
            findings.append(CarcFinding(f"CARC_UNMAPPED_{code}", code, "POTENTIAL_AUDIT", f"Unmapped CARC code {code}", f"CARC code {code} is not in the active static mapping table.", RULES_VERSION, _resolve_citations_compat(("FED-ERISA-EOB-NOTICE",), service_date), ("UNMAPPED_CARC",)))
            continue
        extra_cites = list(spec.citation_ids)
        extra_flags = [f"CARC_{code}", spec.category]
        if NSA_BALANCE_BILL_RE.search(text):
            extra_cites.extend(("FED-NSA-EMERGENCY-OON", "FED-NSA-IDR", "NSA_149_130", "NSA_149_410_420"))
            extra_flags.append("NSA_BALANCE_BILL_SIGNAL")
        if re.search(r"\b(?:sb\s*1071|outpatient coinsurance|coinsurance cap)\b", text, re.IGNORECASE):
            extra_cites.append("PA-SB1071-COINSURANCE")
            extra_flags.append("PA_SB1071_SIGNAL")
        if re.search(r"\b(?:act\s*252|disclosure|balance bill)\b", text, re.IGNORECASE):
            extra_cites.append("PA-ACT252-DISCLOSURE")
            extra_flags.append("PA_ACT_252_SIGNAL")
        if COLLECTIONS_RE.search(text):
            extra_cites.extend(("FDCPA_REG_F_1006", "PA-FCEUA", "PA-SOL-5525", "PA_FCEUA_73_PS_2270", "PA_SOL_42_PACS_5525"))
            extra_flags.append("COLLECTIONS_SIGNAL")
        if FDCPA_REG_F_RE.search(text):
            extra_cites.extend(("FDCPA_REG_F_1006", "PA_FCEUA_73_PS_2270"))
            extra_flags.append("FDCPA_REG_F_SIGNAL")
        if re.search(r"\b(?:statute of limitations|time[- ]barred|four[- ]year|4[- ]year|5525)\b", text, re.IGNORECASE):
            extra_cites.extend(("PA-SOL-5525", "PA_SOL_42_PACS_5525", "FDCPA_REG_F_1006"))
            extra_flags.append("TIME_BARRED_DEBT_SIGNAL")
        if PRICE_TRANSPARENCY_RE.search(text):
            extra_cites.extend(("ACA_TRANSPARENCY_147_210", "HOSPITAL_PRICE_180"))
            extra_flags.append("PRICE_TRANSPARENCY_SIGNAL")
        if APPEAL_RIGHTS_RE.search(text):
            extra_cites.extend(("ACA_INTERNAL_APPEAL_147_136", "FED-ERISA-EOB-NOTICE"))
            extra_flags.append("APPEAL_RIGHTS_SIGNAL")
        if PA_UTPCPL_RE.search(text):
            extra_cites.append("PA_UTPCPL_73_PS_201")
            extra_flags.append("PA_UTPCPL_SIGNAL")
        if NONPROFIT_HOSPITAL_RE.search(text):
            extra_cites.append("FED-IRC-501R")
            extra_flags.append("NONPROFIT_HOSPITAL_SIGNAL")
        if UNBUNDLED_RE.search(text) or spec.requires_ncci_check:
            extra_flags.append("NCCI_CHECK_REQUIRED")
        if spec.requires_fmv_check:
            extra_flags.append("FMV_CHECK_REQUIRED")
        if spec.requires_provider_action:
            extra_flags.append("PROVIDER_RESUBMISSION_CHECK")
        # dedupe cites
        dedup = []
        seen = set()
        for cid in extra_cites:
            if cid not in seen:
                seen.add(cid); dedup.append(cid)
        findings.append(CarcFinding(f"CARC_{code}_{spec.category}", code, spec.default_severity, spec.summary, text or spec.summary, RULES_VERSION, _resolve_citations_compat(dedup, service_date), tuple(dict.fromkeys(extra_flags))))
    return findings

# ---------------------------------------------------------------------------
# v2 rationale / service-date helpers.
#
# Reconstructed from the retained bytecode of the unreleased revision plus
# tests/test_service_date_validation.py and tests/test_rationale_performance.py.
# The registry is kept local so the public citation API above is unchanged.
# See docs/SOURCE_RECOVERY.md.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _CarcAuthority:
    citation_id: str
    jurisdiction: str
    code_cite: str
    effective_date: date
    deletion_date: date | None
    patient_remedy: str
    trigger_flags: tuple[str, ...]

    def is_active_on(self, service_date: date) -> bool:
        if service_date < self.effective_date:
            return False
        if self.deletion_date is not None and service_date >= self.deletion_date:
            return False
        return True


_CARC_AUTHORITIES: tuple[_CarcAuthority, ...] = (
    _CarcAuthority(
        citation_id='NSA_149_120',
        jurisdiction='FEDERAL',
        code_cite='45 CFR § 149.120',
        effective_date=date(2022, 1, 1),
        deletion_date=None,
        patient_remedy='Verify in-network cost-sharing calculation and separate written notice-and-consent.',
        trigger_flags=('nsa_balance_billing', 'BALANCE_BILL_SIGNAL', 'CARC_45')
    ),
    _CarcAuthority(
        citation_id='NSA_149_130',
        jurisdiction='FEDERAL',
        code_cite='45 CFR § 149.130',
        effective_date=date(2022, 1, 1),
        deletion_date=None,
        patient_remedy='Challenge air ambulance balance billing and verify qualifying payment amount rules.',
        trigger_flags=('nsa_air_ambulance', 'BALANCE_BILL_SIGNAL')
    ),
    _CarcAuthority(
        citation_id='FDCPA_REG_F_1006_34',
        jurisdiction='FEDERAL',
        code_cite='12 CFR § 1006.34',
        effective_date=date(2021, 11, 30),
        deletion_date=None,
        patient_remedy='Request debt validation notice and consistent itemization date details from collector.',
        trigger_flags=('fdcpa_collection', 'COLLECTIONS_SIGNAL', 'CARC_16', 'CARC_23')
    ),
    _CarcAuthority(
        citation_id='PA_ACT_252_DISCLOSURE',
        jurisdiction='PA',
        code_cite='PA Act 252 (2023)',
        effective_date=date(2024, 1, 1),
        deletion_date=None,
        patient_remedy='Check required provider billing disclosures and file a PA Insurance Department review if violated.',
        trigger_flags=('pa_disclosure_deficiency', 'BALANCE_BILL_SIGNAL')
    ),
    _CarcAuthority(
        citation_id='PA_SB_1071_OUTPATIENT_CAP',
        jurisdiction='PA',
        code_cite='PA SB 1071',
        effective_date=date(2025, 1, 1),
        deletion_date=None,
        patient_remedy='Audit outpatient coinsurance against statutory cap and appeal excess patient responsibility.',
        trigger_flags=('pa_outpatient_coinsurance_cap', 'PA_SB1071_SIGNAL', 'CARC_2', 'OUTPATIENT_COST_SHARE')
    ),
    _CarcAuthority(
        citation_id='PA_FCEUA_73_PS_2270_4',
        jurisdiction='PA',
        code_cite='73 P.S. § 2270.4',
        effective_date=date(2000, 1, 1),
        deletion_date=None,
        patient_remedy='Document deceptive or unverified collection practices under PA FCEUA and UTPCPL.',
        trigger_flags=('improper_collection', 'active_dispute', 'COLLECTIONS_SIGNAL', 'SOL_CHECK_REQUIRED')
    ),
    _CarcAuthority(
        citation_id='PA_SOL_42_PACS_5525_A',
        jurisdiction='PA',
        code_cite='42 Pa.C.S. § 5525(a)',
        effective_date=date(1978, 1, 1),
        deletion_date=None,
        patient_remedy='Check whether claim or collection action falls outside the 4-year Pennsylvania limitation period.',
        trigger_flags=('time_barred_debt', 'SOL_CHECK_REQUIRED', 'COLLECTIONS_SIGNAL')
    ),
    _CarcAuthority(
        citation_id='IRC_501R_FAP',
        jurisdiction='FEDERAL',
        code_cite='26 U.S.C. § 501(r)',
        effective_date=date(2015, 12, 29),
        deletion_date=None,
        patient_remedy='Request nonprofit hospital financial assistance policy (FAP) screening before extraordinary collection.',
        trigger_flags=('HOSPITAL_FAP_SIGNAL', 'COLLECTIONS_SIGNAL')
    ),
)

_CARC_RULE_SPECS: dict[str, tuple[str, str, str, tuple[str, ...]]] = {
    '2': ('CARC_2_PATIENT_COST_SHARE', 'CRITICAL_OVERCHARGE', 'Patient coinsurance cost-share requires statutory cap audit', ('CARC_2', 'OUTPATIENT_COST_SHARE')),
    '16': ('CARC_16_ADMIN_DENIAL', 'POTENTIAL_AUDIT', 'Claim/service lacks information or carries collection validation trigger', ('CARC_16',)),
    '23': ('CARC_23_PRIOR_PAYER_IMPACT', 'POTENTIAL_AUDIT', 'Prior payer adjudication impact requires balance and validation review', ('CARC_23',)),
    '45': ('CARC_45_FEE_SCHEDULE_ADJUSTMENT', 'POTENTIAL_AUDIT', 'Charge exceeds fee schedule or maximum allowable; verify FMV and NSA protections', ('CARC_45', 'FMV_CHECK_REQUIRED')),
    '97': ('CARC_97_BUNDLING_EDIT', 'CRITICAL_OVERCHARGE', 'Benefit included in payment for another service; verify NCCI PTP edit', ('CARC_97', 'NCCI_CHECK_REQUIRED')),
}

_RATIONALE_SIGNAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ('BALANCE_BILL_SIGNAL', re.compile('\\b(?:out[- ]of[- ]network|balance bill(?:ing)?|non[- ]participating)\\b', re.IGNORECASE)),
    ('NSA_AIR_AMBULANCE', re.compile('\\bair ambulance\\b', re.IGNORECASE)),
    ('COLLECTIONS_SIGNAL', re.compile('\\b(?:collection(?:s| agency)?|third[- ]party collector|validation notice)\\b', re.IGNORECASE)),
    ('PA_DISCLOSURE_SIGNAL', re.compile('\\b(?:act 252|provider disclosure|surprise billing notice)\\b', re.IGNORECASE)),
    ('PA_SB1071_SIGNAL', re.compile('\\b(?:sb 1071|outpatient coinsurance|coinsurance cap)\\b', re.IGNORECASE)),
    ('HOSPITAL_FAP_SIGNAL', re.compile('\\b(?:financial assistance|charity care|501\\(r\\))\\b', re.IGNORECASE)),
    ('SOL_CHECK_REQUIRED', re.compile('\\b(?:time[- ]barred|statute of limitations)\\b', re.IGNORECASE)),
)


def _parse_service_date(raw_value: Any) -> date:
    """Parse claim service_date from ISO string; raise ValueError if invalid."""
    if isinstance(raw_value, date):
        return raw_value
    if not isinstance(raw_value, str) or not raw_value.strip():
        raise ValueError("Missing or non-string service_date")
    normalized = raw_value.strip()
    if len(normalized) != 10 or normalized[4] != "-" or normalized[7] != "-":
        raise ValueError(f"Service date must match YYYY-MM-DD: {raw_value!r}")
    return date.fromisoformat(normalized)


def extract_rationale_signals(rationale_text: str | None) -> set[str]:
    """Return the set of signal flags whose regex matches ``rationale_text``."""
    if not rationale_text:
        return set()
    matched_signals: set[str] = set()
    for flag_name, pattern in _RATIONALE_SIGNAL_PATTERNS:
        if pattern.search(rationale_text) is None:
            continue
        matched_signals.add(flag_name)
    return matched_signals


def resolve_active_citations(
    service_date: date,
    active_flags: Iterable[str],
    registry: Iterable[_CarcAuthority] = _CARC_AUTHORITIES,
) -> list[dict[str, str]]:
    """Return deterministic, effective-date-filtered citation dicts for active flags."""
    flag_set = {f.strip() for f in active_flags if f and f.strip()}
    matched: list[dict[str, str]] = []
    for authority in registry:
        if not authority.is_active_on(service_date):
            continue
        if not flag_set.intersection(authority.trigger_flags):
            continue
        matched.append(
            {
                "citation_id": authority.citation_id,
                "jurisdiction": authority.jurisdiction,
                "code_cite": authority.code_cite,
                "patient_remedy": authority.patient_remedy,
            }
        )
    return matched


def _evaluate_claim_findings(
    claim: Mapping[str, Any],
    *,
    registry: Iterable[_CarcAuthority] = _CARC_AUTHORITIES,
) -> list[dict[str, Any]]:
    """Evaluate CARC codes and rationale signals on a claim.

    Attaches date-gated citations and returns findings sorted by
    (severity, carc_code, rule_id).
    """
    service_dt = _parse_service_date(claim.get("service_date"))
    rationale = str(claim.get("rationale_text") or "")
    rationale_signals = extract_rationale_signals(rationale)
    raw_codes = claim.get("carc_codes") or []
    normalized_codes = sorted(
        {str(code).strip() for code in raw_codes if str(code).strip()}
    )
    findings: list[dict[str, Any]] = []
    for code in normalized_codes:
        spec = _CARC_RULE_SPECS.get(code)
        if spec is None:
            continue
        rule_id, severity, summary, base_flags = spec
        combined_flags = sorted(set(base_flags) | rationale_signals)
        citations = resolve_active_citations(
            service_dt, combined_flags, registry=registry
        )
        findings.append(
            {
                "rule_id": rule_id,
                "carc_code": code,
                "severity": severity,
                "summary": summary,
                "flags": combined_flags,
                "citations": citations,
            }
        )
    findings.sort(
        key=lambda finding: (
            finding["severity"],
            finding["carc_code"],
            finding["rule_id"],
        )
    )
    return findings
