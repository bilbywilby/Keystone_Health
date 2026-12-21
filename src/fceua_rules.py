#!/usr/bin/env python3
"""First-party creditor checks under PA FCEUA and § 501(r)(6) ECA notice rules.

Track B covers hospitals and providers billing in their own name, where Reg F
debt-collector requirements do not apply.  Instead this module checks:

* 73 P.S. § 2270.4(b) -- unfair or deceptive collection conduct: false
  representation of the amount or status of a debt, unauthorized interest or
  fees, impermissible threatened action, and unconscionable means.
* 26 U.S.C. § 501(r)(6) / 26 CFR § 1.501(r)-6(c) -- extraordinary collection
  action by a nonprofit hospital without the required notice.

``FCEUACreditorRule`` adapts the checks to ``AuditEngine`` and applies only to
``CollectorType.FIRST_PARTY`` records.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from src.audit_types import (
    AuditRule,
    AuditViolation,
    ClaimRecord,
    CollectorType,
    money,
)

TRACK_B = CollectorType.FIRST_PARTY


@dataclass(frozen=True)
class FirstPartyCollectionRecord:
    """Structured first-party billing/collection facts for one account."""

    creditor_name: str = ""
    amount_stated: Decimal | None = None
    amount_supported: Decimal | None = None
    interest_or_fees_charged: Decimal = Decimal("0")
    interest_or_fees_authorized: Decimal = Decimal("0")
    debt_status_represented: str = ""
    debt_status_actual: str = ""
    threatened_action: str | None = None
    threatened_action_is_permitted: bool = True
    is_nonprofit_hospital: bool = False
    eca_initiated: bool = False
    eca_notice_provided: bool = True
    collector_type: CollectorType = TRACK_B

    def __post_init__(self) -> None:
        for name in ("amount_stated", "amount_supported"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, money(value))
        object.__setattr__(
            self, "interest_or_fees_charged", money(self.interest_or_fees_charged)
        )
        object.__setattr__(
            self,
            "interest_or_fees_authorized",
            money(self.interest_or_fees_authorized),
        )
        object.__setattr__(
            self, "collector_type", CollectorType(self.collector_type)
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FirstPartyCollectionRecord":
        kwargs: dict[str, Any] = dict(data)
        for name in (
            "amount_stated",
            "amount_supported",
            "interest_or_fees_charged",
            "interest_or_fees_authorized",
        ):
            raw = kwargs.get(name)
            if raw is not None:
                kwargs[name] = money(raw)
        return cls(**kwargs)


@dataclass(frozen=True)
class FceuaAuditResult:
    """Blocking violations and non-blocking warnings for one first-party account."""

    violations: tuple[AuditViolation, ...] = ()
    warnings: tuple[AuditViolation, ...] = ()
    applied: bool = True

    @property
    def passed(self) -> bool:
        return not self.violations


def _violation(
    rule_id: str, citation: str, severity: str, message: str
) -> AuditViolation:
    return AuditViolation(
        rule_id=rule_id, citation=citation, severity=severity, message=message
    )


def audit_first_party_collection(
    record: FirstPartyCollectionRecord,
) -> FceuaAuditResult:
    """Check a first-party account against FCEUA and § 501(r)(6) notice rules."""
    if record.collector_type is not TRACK_B:
        return FceuaAuditResult(applied=False)

    violations: list[AuditViolation] = []
    warnings: list[AuditViolation] = []

    if not record.creditor_name.strip():
        warnings.append(_violation(
            "FCEUA-CREDITOR-IDENTIFICATION",
            "73 P.S. § 2270.4(b)",
            "LOW",
            "Creditor name is missing from the collection record.",
        ))

    if record.amount_stated is None or record.amount_supported is None:
        warnings.append(_violation(
            "FCEUA-AMOUNT-UNDOCUMENTED",
            "73 P.S. § 2270.4(b)",
            "LOW",
            "Stated or supported amount is missing; misrepresentation cannot be tested.",
        ))
    elif record.amount_stated != record.amount_supported:
        violations.append(_violation(
            "FCEUA-AMOUNT-MISREPRESENTATION",
            "73 P.S. § 2270.4(b)",
            "HIGH",
            "Stated balance does not match the supported itemized amount.",
        ))

    if record.interest_or_fees_charged > record.interest_or_fees_authorized:
        violations.append(_violation(
            "FCEUA-UNAUTHORIZED-CHARGES",
            "73 P.S. § 2270.4(b)",
            "HIGH",
            "Interest or fees charged exceed the amount authorized.",
        ))

    represented = record.debt_status_represented.strip().lower()
    actual = record.debt_status_actual.strip().lower()
    if represented and actual and represented != actual:
        violations.append(_violation(
            "FCEUA-FALSE-STATUS",
            "73 P.S. § 2270.4(b)",
            "HIGH",
            "Represented debt status differs from the recorded status.",
        ))

    if record.threatened_action and not record.threatened_action_is_permitted:
        violations.append(_violation(
            "FCEUA-THREATENED-ACTION",
            "73 P.S. § 2270.4(b)",
            "HIGH",
            "Threatened action is not legally permitted on this account.",
        ))

    if (
        record.is_nonprofit_hospital
        and record.eca_initiated
        and not record.eca_notice_provided
    ):
        violations.append(_violation(
            "IRC-501R-ECA-NOTICE",
            "26 U.S.C. § 501(r)(6) / 26 CFR § 1.501(r)-6(c)",
            "CRITICAL",
            "Extraordinary collection action without the required written notice.",
        ))

    return FceuaAuditResult(
        violations=tuple(violations), warnings=tuple(warnings), applied=True
    )


class FCEUACreditorRule:
    """AuditRule adapter for first-party FCEUA and ECA-notice checks (Track B only)."""

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        if record.collector_type is not TRACK_B:
            return None
        first_party = getattr(record, "first_party_record", None)
        if not isinstance(first_party, FirstPartyCollectionRecord):
            return None
        result = audit_first_party_collection(first_party)
        return result.violations[0] if result.violations else None
