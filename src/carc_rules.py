#!/usr/bin/env python3
"""Claim Adjustment Reason Code (CARC) classification and consistency checks.

Maps EOB/835 adjustments to denial categories, then reconciles them against the
existing statutory models:

* patient-responsibility (PR) adjustments vs. allowed amounts,
* PA SB 1071 outpatient post-deductible coinsurance cap,
* No Surprises Act balance-billing protections (42 U.S.C. § 300gg-111),
* NCCI bundling denials vs. an active PTP edit reference.

``CarcConsistencyRule`` adapts the checks to ``AuditEngine``.  Standard library
only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum

from src.audit_types import (
    AuditRule,
    AuditViolation,
    ClaimRecord,
    NetworkStatus,
    money,
)

FOUR_PLACES = Decimal("0.0001")
DEFAULT_SB1071_MAX_COINSURANCE = Decimal("0.20")
VALID_GROUP_CODES: frozenset[str] = frozenset({"CO", "PR", "OA", "PI", "CR"})


class CarcCategory(str, Enum):
    PATIENT_COST_SHARING = "PATIENT_COST_SHARING"
    BUNDLING = "BUNDLING"
    MEDICAL_NECESSITY = "MEDICAL_NECESSITY"
    CODING = "CODING"
    COVERAGE = "COVERAGE"
    AUTHORIZATION = "AUTHORIZATION"
    DUPLICATE = "DUPLICATE"
    TIMELY_FILING = "TIMELY_FILING"
    OTHER = "OTHER"


@dataclass(frozen=True)
class CarcDefinition:
    code: str
    category: CarcCategory
    description: str
    patient_responsibility_possible: bool


_CARC_SEED: dict[str, tuple[CarcCategory, str, bool]] = {
    "1": (CarcCategory.PATIENT_COST_SHARING, "Deductible amount", True),
    "2": (CarcCategory.PATIENT_COST_SHARING, "Coinsurance amount", True),
    "3": (CarcCategory.PATIENT_COST_SHARING, "Copay amount", True),
    "4": (CarcCategory.CODING, "Procedure code inconsistent with modifier or required component missing", False),
    "5": (CarcCategory.CODING, "Procedure code inconsistent with place of service", False),
    "6": (CarcCategory.CODING, "Procedure code inconsistent with patient age", False),
    "7": (CarcCategory.CODING, "Procedure code inconsistent with diagnosis", False),
    "8": (CarcCategory.CODING, "Procedure code inconsistent with provider type or specialty", False),
    "10": (CarcCategory.MEDICAL_NECESSITY, "Services not reasonable or necessary", False),
    "11": (CarcCategory.CODING, "Diagnosis inconsistent with procedure", False),
    "16": (CarcCategory.OTHER, "Claim lacks information or has submission/billing error", False),
    "18": (CarcCategory.DUPLICATE, "Exact duplicate claim or service", False),
    "22": (CarcCategory.COVERAGE, "Care may be covered by another payer (COB)", False),
    "23": (CarcCategory.OTHER, "Charge exceeds fee schedule or maximum allowable", False),
    "27": (CarcCategory.COVERAGE, "Expenses incurred after coverage terminated", False),
    "29": (CarcCategory.TIMELY_FILING, "Time limit for filing has expired", False),
    "45": (CarcCategory.OTHER, "Charge exceeds fee schedule, maximum allowable, or contracted fee", False),
    "50": (CarcCategory.MEDICAL_NECESSITY, "Not deemed a medical necessity", False),
    "96": (CarcCategory.COVERAGE, "Non-covered charge(s)", False),
    "97": (CarcCategory.BUNDLING, "Benefit included in payment for another service", False),
    "109": (CarcCategory.COVERAGE, "Claim not covered by this payer", False),
    "197": (CarcCategory.AUTHORIZATION, "Preauthorization absent", False),
    "204": (CarcCategory.COVERAGE, "Service not covered under the plan", False),
    "234": (CarcCategory.BUNDLING, "Procedure not paid separately", False),
    "242": (CarcCategory.COVERAGE, "Services not provided by network provider", False),
}

CARC_DEFINITIONS: dict[str, CarcDefinition] = {
    code: CarcDefinition(code, category, description, pr_possible)
    for code, (category, description, pr_possible) in _CARC_SEED.items()
}

_COST_SHARING_CODES: frozenset[str] = frozenset(
    code
    for code, definition in CARC_DEFINITIONS.items()
    if definition.category is CarcCategory.PATIENT_COST_SHARING
)
_BUNDLING_CODES: frozenset[str] = frozenset(
    code
    for code, definition in CARC_DEFINITIONS.items()
    if definition.category is CarcCategory.BUNDLING
)


def classify_carc(code: str) -> CarcDefinition | None:
    """Return the definition for a CARC code, or None when unknown."""
    return CARC_DEFINITIONS.get(str(code).strip().upper())


@dataclass(frozen=True)
class CarcAdjustment:
    """One claim adjustment from an EOB/835: CARC, group code, and amount."""

    code: str
    amount: Decimal
    group_code: str = "CO"
    reason: str = ""
    line_index: int = 1

    def __post_init__(self) -> None:
        code = str(self.code).strip().upper()
        if not code:
            raise ValueError("code must be non-empty")
        object.__setattr__(self, "code", code)
        group = str(self.group_code).strip().upper()
        if group not in VALID_GROUP_CODES:
            raise ValueError(f"group_code must be one of {sorted(VALID_GROUP_CODES)}")
        object.__setattr__(self, "group_code", group)
        if isinstance(self.amount, bool):
            raise ValueError("amount cannot be a boolean")
        object.__setattr__(self, "amount", money(self.amount))
        if self.amount < Decimal("0.00"):
            raise ValueError("amount cannot be negative")
        if (
            isinstance(self.line_index, bool)
            or not isinstance(self.line_index, int)
            or self.line_index < 1
        ):
            raise ValueError("line_index must be a positive integer")


@dataclass(frozen=True)
class CarcAuditResult:
    violations: tuple[AuditViolation, ...] = ()
    warnings: tuple[AuditViolation, ...] = ()

    @property
    def passed(self) -> bool:
        return not self.violations


def _violation(
    rule_id: str, citation: str, severity: str, message: str
) -> AuditViolation:
    return AuditViolation(
        rule_id=rule_id, citation=citation, severity=severity, message=message
    )


def audit_carc_adjustments(
    adjustments: Iterable[CarcAdjustment],
    *,
    allowed_amount: Decimal | None = None,
    outpatient_post_deductible: bool = False,
    sb1071_max_coinsurance: Decimal = DEFAULT_SB1071_MAX_COINSURANCE,
    nsa_protected: bool = False,
    nsa_network_unknown: bool = False,
    ncci_edit_active: bool = False,
) -> CarcAuditResult:
    """Classify adjustments and flag cost-sharing, bundling, and statutory conflicts."""
    items = list(adjustments)
    violations: list[AuditViolation] = []
    warnings: list[AuditViolation] = []

    allowed = money(allowed_amount) if allowed_amount is not None else None
    cap = Decimal(str(sb1071_max_coinsurance))
    if not cap.is_finite() or cap < Decimal("0") or cap > Decimal("1"):
        raise ValueError("sb1071_max_coinsurance must be between 0 and 1")

    patient_cost_share = Decimal("0.00")
    coinsurance = Decimal("0.00")
    nsa_flagged = False
    seen: Counter[tuple[str, str, Decimal, int]] = Counter()

    for item in items:
        definition = classify_carc(item.code)
        if definition is None:
            warnings.append(_violation(
                "CARC-UNKNOWN-CODE",
                f"X12 CARC {item.code}",
                "LOW",
                f"Unrecognized adjustment code {item.code} on line {item.line_index}.",
            ))
        else:
            if item.group_code == "PR" and not definition.patient_responsibility_possible:
                warnings.append(_violation(
                    "CARC-PR-NONCOSTSHARING",
                    f"X12 CARC {item.code} / group PR",
                    "MEDIUM",
                    "Patient-responsibility group used for a non-cost-sharing reason code.",
                ))
            if item.group_code == "CO" and definition.patient_responsibility_possible:
                warnings.append(_violation(
                    "CARC-CO-COSTSHARING",
                    f"X12 CARC {item.code} / group CO",
                    "MEDIUM",
                    "Contractual-obligation group used for a cost-sharing reason code.",
                ))

        if item.group_code == "PR":
            if definition is not None and definition.category is CarcCategory.PATIENT_COST_SHARING:
                patient_cost_share += item.amount
                if item.code == "2":
                    coinsurance += item.amount
            if nsa_protected and item.amount > Decimal("0.00") and not nsa_flagged:
                nsa_flagged = True
                violations.append(_violation(
                    "CARC-NSA-BALANCE-BILLING",
                    "42 U.S.C. § 300gg-111 / 45 CFR § 149",
                    "CRITICAL",
                    "Patient-responsibility adjustment on an NSA-protected claim.",
                ))

        seen[(item.code, item.group_code, item.amount, item.line_index)] += 1

        if item.code in _BUNDLING_CODES and not ncci_edit_active:
            warnings.append(_violation(
                "CARC-BUNDLING-WITHOUT-NCCI",
                f"X12 CARC {item.code}",
                "MEDIUM",
                "Bundling denial without an active NCCI PTP edit reference.",
            ))

    for (code, group, amount, line_index), count in sorted(seen.items()):
        if count > 1:
            warnings.append(_violation(
                "CARC-DUPLICATE-ADJUSTMENT",
                f"X12 CARC {code} / group {group}",
                "LOW",
                f"Duplicate adjustment on line {line_index} repeated {count} times.",
            ))

    if nsa_network_unknown and any(item.group_code == "PR" for item in items):
        warnings.append(_violation(
            "CARC-NSA-NETWORK-UNKNOWN",
            "42 U.S.C. § 300gg-111 / 45 CFR § 149",
            "MEDIUM",
            "Network status is unknown for an emergency or in-network-facility claim; "
            "NSA review is required.",
        ))

    if allowed is not None:
        if patient_cost_share > allowed:
            violations.append(_violation(
                "CARC-PATIENT-RESPONSIBILITY-EXCEEDS-ALLOWED",
                "EOB adjustment reconciliation",
                "HIGH",
                "Patient cost-sharing exceeds the allowed amount.",
            ))
        if outpatient_post_deductible and allowed > Decimal("0.00"):
            rate = (coinsurance / allowed).quantize(
                FOUR_PLACES, rounding=ROUND_HALF_UP
            )
            if rate > cap:
                violations.append(_violation(
                    "CARC-SB1071-COINSURANCE-CAP",
                    "PA SB 1071 (Outpatient Coinsurance Cap)",
                    "HIGH",
                    f"Post-deductible outpatient coinsurance rate {rate * 100}% exceeds cap.",
                ))

    return CarcAuditResult(violations=tuple(violations), warnings=tuple(warnings))


class CarcConsistencyRule:
    """AuditRule adapter that reconciles ``carc_adjustments`` on a claim."""

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        adjustments = getattr(record, "carc_adjustments", ())
        if not adjustments:
            return None
        allowed = getattr(record, "allowed_amount", fmv_amount)
        nsa_protected = (
            record.network_status is NetworkStatus.OUT_OF_NETWORK
            and (record.is_emergency_service or record.at_in_network_facility)
        )
        result = audit_carc_adjustments(
            adjustments,
            allowed_amount=allowed,
            outpatient_post_deductible=bool(
                getattr(record, "is_outpatient_service", False)
            ),
            nsa_protected=nsa_protected,
            nsa_network_unknown=(
                record.network_status is NetworkStatus.UNKNOWN
                and (record.is_emergency_service or record.at_in_network_facility)
            ),
            ncci_edit_active=bool(getattr(record, "ncci_edit_active", False)),
        )
        return result.violations[0] if result.violations else next(
            (
                warning
                for warning in result.warnings
                if warning.rule_id == "CARC-NSA-NETWORK-UNKNOWN"
            ),
            None,
        )


# ---------------------------------------------------------------------------
# Strategic CARC detection
# ---------------------------------------------------------------------------

GENERIC_RARCS: frozenset[str] = frozenset({"N115", "N130"})
STRATEGIC_CARCS: frozenset[str] = frozenset({"99", "96", "204", "16", "11", "4"})
DEFAULT_OVERTURN_BASELINE = Decimal("0.41")

_REASON_CATEGORY_KEYWORDS: tuple[tuple[CarcCategory, tuple[str, ...]], ...] = (
    (
        CarcCategory.MEDICAL_NECESSITY,
        ("medical necessity", "medically necessary", "not necessary"),
    ),
    (CarcCategory.CODING, ("modifier", "coding", "cpt", "icd", "diagnosis")),
    (
        CarcCategory.COVERAGE,
        ("not covered", "coverage", "benefit", "excluded", "plan"),
    ),
    (CarcCategory.DUPLICATE, ("duplicate",)),
    (CarcCategory.AUTHORIZATION, ("authorization", "prior auth", "preauth")),
    (CarcCategory.TIMELY_FILING, ("timely", "deadline", "filing limit")),
    (CarcCategory.BUNDLING, ("bundl", "ncci", "ptp")),
)


def _infer_appeal_category(text: str) -> CarcCategory | None:
    lowered = text.lower()
    for category, keywords in _REASON_CATEGORY_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return category
    return None


@dataclass(frozen=True)
class CarcContext:
    """Adjustment plus the surrounding signals used to detect strategic coding."""

    code: str
    group_code: str = "CO"
    rarc_code: str | None = None
    appeal_reason: str | None = None
    overturn_rate: Decimal | None = None
    cpt_overturn_average: Decimal | None = None
    abn_on_file: bool = True

    def __post_init__(self) -> None:
        code = str(self.code).strip().upper()
        group = str(self.group_code).strip().upper()
        if "-" in code:
            prefix, rest = code.split("-", 1)
            if prefix in VALID_GROUP_CODES and rest.strip():
                group = prefix
                code = rest.strip()
        if not code:
            raise ValueError("code must be non-empty")
        object.__setattr__(self, "code", code)
        if group not in VALID_GROUP_CODES:
            raise ValueError(f"group_code must be one of {sorted(VALID_GROUP_CODES)}")
        object.__setattr__(self, "group_code", group)
        if self.rarc_code is not None:
            object.__setattr__(self, "rarc_code", str(self.rarc_code).strip().upper())
        if self.appeal_reason is not None:
            cleaned = self.appeal_reason.strip()
            object.__setattr__(self, "appeal_reason", cleaned or None)
        for name in ("overturn_rate", "cpt_overturn_average"):
            value = getattr(self, name)
            if value is None:
                continue
            dec = Decimal(str(value))
            if not dec.is_finite() or dec < Decimal("0") or dec > Decimal("1"):
                raise ValueError(f"{name} must be a rate between 0 and 1")
            object.__setattr__(self, name, dec)


@dataclass(frozen=True)
class StrategicCarcAssessment:
    """Alignment of the three strategic-coding tells for one adjustment."""

    code: str
    is_strategic: bool
    score: int
    signals: tuple[str, ...]
    findings: tuple[AuditViolation, ...] = ()

    @property
    def flagged(self) -> bool:
        return bool(self.findings)


def assess_strategic_carc(context: CarcContext) -> StrategicCarcAssessment:
    """Score a CARC for strategic-coding signals and emit targeted findings."""
    definition = classify_carc(context.code)
    signals: list[str] = []

    if context.code in STRATEGIC_CARCS:
        signals.append("strategic_code")
    generic_rarc = context.rarc_code is None or context.rarc_code in GENERIC_RARCS
    if generic_rarc:
        signals.append("generic_or_missing_rarc")

    mismatch = False
    if context.appeal_reason and definition is not None:
        inferred = _infer_appeal_category(context.appeal_reason)
        if inferred is not None and inferred is not definition.category:
            mismatch = True
            signals.append("appeal_reason_mismatch")

    baseline = (
        context.cpt_overturn_average
        if context.cpt_overturn_average is not None
        else DEFAULT_OVERTURN_BASELINE
    )
    high_overturn = (
        context.overturn_rate is not None and context.overturn_rate > baseline
    )
    if high_overturn:
        signals.append("high_overturn_rate")

    findings: list[AuditViolation] = []
    if context.code == "16" and context.rarc_code == "N115":
        findings.append(_violation(
            "CARC-STRATEGIC-HIGH",
            "X12 CARC 16 / RARC N115",
            "HIGH",
            "Generic 'lacks information' denial with no specific policy citation.",
        ))
    elif (
        context.code in STRATEGIC_CARCS
        and context.code != "99"
        and len(signals) >= 2
    ):
        severity = "HIGH" if len(signals) >= 3 else "MEDIUM"
        findings.append(_violation(
            "CARC-STRATEGIC-CODING",
            f"X12 CARC {context.code}",
            severity,
            "CARC appears routine but the surrounding signals suggest a hidden "
            "coverage determination.",
        ))
    if context.code == "99":
        findings.append(_violation(
            "CARC-NO-DEFINED-MEANING",
            "X12 CARC 99",
            "LOW",
            "CARC 99 has no defined meaning; its presence is itself a finding.",
        ))
    if context.code == "204" and context.group_code == "PR" and not context.abn_on_file:
        findings.append(_violation(
            "CARC-ABN-MISSING",
            "X12 CARC 204 / group PR",
            "HIGH",
            "Patient responsibility shifted for a non-covered service without an ABN on file.",
        ))

    return StrategicCarcAssessment(
        code=context.code,
        is_strategic=context.code in STRATEGIC_CARCS and len(signals) >= 2,
        score=len(signals),
        signals=tuple(signals),
        findings=tuple(findings),
    )


def assess_strategic_carcs(contexts: Iterable[CarcContext]) -> CarcAuditResult:
    """Assess a batch of CARC contexts and collect all targeted findings."""
    violations: list[AuditViolation] = []
    for context in contexts:
        violations.extend(assess_strategic_carc(context).findings)
    return CarcAuditResult(violations=tuple(violations))


# ---------------------------------------------------------------------------
# Compound strategic rules
# ---------------------------------------------------------------------------

STRATEGIC_OVERTURN_THRESHOLD = Decimal("0.41")
OA99_MEDIUM_THRESHOLD = 2
OA99_HIGH_THRESHOLD = 3


def _normalize_group_code(value: str) -> str:
    raw = str(value).strip().upper()
    if "-" in raw:
        group, code = raw.split("-", 1)
        if group in VALID_GROUP_CODES and code.strip():
            return f"{group}-{code.strip()}"
    return raw


def _coerce_rate(value: object, field_name: str) -> Decimal | None:
    if value is None:
        return None
    dec = Decimal(str(value))
    if not dec.is_finite() or dec < Decimal("0") or dec > Decimal("1"):
        raise ValueError(f"{field_name} must be a rate between 0 and 1")
    return dec


def evaluate_compound_strategic_rules(
    adjustments: Iterable[object],
    rarcs: Iterable[str] = (),
    *,
    abn_on_file: bool | None = None,
    overturn_rate: object | None = None,
    oa99_batch_count: int = 0,
) -> list[dict[str, object]]:
    """Evaluate CO-16 + generic RARC, PR-204 without ABN, and OA-99 volume rules."""
    norm_rarcs = {
        str(item).strip().upper() for item in rarcs if str(item).strip()
    }
    generic_matched = sorted(norm_rarcs & GENERIC_RARCS)
    has_generic_or_missing_rarc = (not norm_rarcs) or bool(generic_matched)
    rate = _coerce_rate(overturn_rate, "overturn_rate")
    elevated_overturn = rate is not None and rate >= STRATEGIC_OVERTURN_THRESHOLD

    if isinstance(oa99_batch_count, bool) or not isinstance(oa99_batch_count, int):
        raise ValueError("oa99_batch_count must be a non-negative integer")
    if oa99_batch_count < 0:
        raise ValueError("oa99_batch_count must be a non-negative integer")

    findings: list[dict[str, object]] = []
    emitted: set[str] = set()
    claim_oa99_count = 0

    for item in adjustments:
        if isinstance(item, CarcAdjustment):
            raw_code = f"{item.group_code}-{item.code}"
        elif isinstance(item, (tuple, list)) and item:
            raw_code = str(item[0])
        else:
            raw_code = str(item)
        code = _normalize_group_code(raw_code)

        if (
            code == "CO-16"
            and has_generic_or_missing_rarc
            and "CARC-CO16-GENERIC-RARC" not in emitted
        ):
            signals = 2 + (1 if elevated_overturn else 0)
            emitted.add("CARC-CO16-GENERIC-RARC")
            findings.append(
                {
                    "rule_id": "CARC-CO16-GENERIC-RARC",
                    "severity": "HIGH" if signals >= 3 else "MEDIUM",
                    "signals": signals,
                    "rarcs": generic_matched or ["MISSING"],
                }
            )
        elif (
            code == "PR-204"
            and not bool(abn_on_file)
            and "CARC-PR204-NO-ABN" not in emitted
        ):
            signals = 2 + (1 if elevated_overturn else 0)
            emitted.add("CARC-PR204-NO-ABN")
            findings.append(
                {
                    "rule_id": "CARC-PR204-NO-ABN",
                    "severity": "HIGH" if signals >= 3 else "MEDIUM",
                    "signals": signals,
                }
            )
        elif code == "OA-99":
            claim_oa99_count += 1

    total_oa99 = max(claim_oa99_count, oa99_batch_count)
    if total_oa99 >= OA99_MEDIUM_THRESHOLD and "CARC-OA99-VOLUME" not in emitted:
        findings.append(
            {
                "rule_id": "CARC-OA99-VOLUME",
                "severity": (
                    "HIGH"
                    if total_oa99 >= OA99_HIGH_THRESHOLD or elevated_overturn
                    else "MEDIUM"
                ),
                "count": total_oa99,
            }
        )

    return findings
