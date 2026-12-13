#!/usr/bin/env python3
"""Reg F validation-notice and 30-day dispute-window rules (Track A).

Structured checks for third-party debt collectors under 15 U.S.C. § 1692g
and 12 CFR Part 1006 (Regulation F):

* ``audit_validation_notice`` returns blocking violations for missing
  statutory disclosures and low-severity warnings for missing safe-harbor
  enhancements.
* ``evaluate_dispute_window`` anchors the 30-day window on receipt date (or
  Reg F's five-business-day mailing presumption), tracks the § 1692g(b)
  cease-collection state, and flags collection activity after a timely
  written dispute.
* ``RegFValidationRule`` / ``DisputeWindowRule`` adapt the checks to
  ``AuditEngine`` and skip cleanly for first-party (Track B) records.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from src.audit_types import (
    AuditRule,
    AuditViolation,
    ClaimRecord,
    CollectorType,
    money,
)

TRACK_A = CollectorType.THIRD_PARTY
ITEMIZATION_ANCHORS: frozenset[str] = frozenset(
    {"last_statement", "charge_off", "last_payment", "transaction", "judgment"}
)
WINDOW_DAYS = 30
MAILING_PRESUMPTION_BUSINESS_DAYS = 5

_DATE_FIELDS = frozenset(
    {
        "itemization_date",
        "notice_date",
        "receipt_date",
        "written_dispute_date",
        "verification_mailed_date",
    }
)
_DECIMAL_FIELDS = frozenset(
    {
        "amount",
        "post_itemization_interest",
        "post_itemization_fees",
        "post_itemization_payments",
        "post_itemization_credits",
        "current_balance",
    }
)


def add_business_days(start: dt.date, days: int) -> dt.date:
    """Add business days (Mon-Fri). No holiday calendar is assumed."""
    if days < 0:
        raise ValueError("days must be non-negative")
    current = start
    added = 0
    while added < days:
        current += dt.timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


@dataclass(frozen=True)
class ValidationNotice:
    """Structured fields from a third-party collector validation notice."""

    collector_name: str = ""
    collector_address: str = ""
    consumer_name: str = ""
    consumer_address: str = ""
    current_creditor_name: str = ""
    original_creditor_name: str | None = None
    current_creditor_is_original: bool = False

    amount: Decimal | None = None
    itemization_date: dt.date | None = None
    itemization_anchor: str | None = None
    post_itemization_interest: Decimal | None = None
    post_itemization_fees: Decimal | None = None
    post_itemization_payments: Decimal | None = None
    post_itemization_credits: Decimal | None = None
    current_balance: Decimal | None = None

    has_mini_miranda: bool = False
    has_validation_info_address: bool = False
    has_30_day_assumed_valid: bool = False
    has_verification_right: bool = False
    has_original_creditor_right: bool = False
    has_cfpb_reference: bool = False
    has_response_prompts: bool = False
    overshadowing_language: str | None = None

    notice_date: dt.date | None = None
    receipt_date: dt.date | None = None
    written_dispute_date: dt.date | None = None
    verification_mailed_date: dt.date | None = None
    collection_activity_dates: tuple[dt.date, ...] = ()
    collector_type: CollectorType = TRACK_A

    def __post_init__(self) -> None:
        for name in _DATE_FIELDS:
            value = getattr(self, name)
            if value is not None and not isinstance(value, dt.date):
                raise TypeError(f"{name} must be a date or None")
        for name in _DECIMAL_FIELDS:
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, money(value))
        object.__setattr__(
            self,
            "collection_activity_dates",
            tuple(self.collection_activity_dates),
        )
        object.__setattr__(
            self, "collector_type", CollectorType(self.collector_type)
        )
        if self.itemization_anchor is not None:
            object.__setattr__(
                self, "itemization_anchor", self.itemization_anchor.strip().lower()
            )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ValidationNotice":
        kwargs: dict[str, Any] = dict(data)
        for name in _DATE_FIELDS:
            raw = kwargs.get(name)
            if raw:
                kwargs[name] = dt.date.fromisoformat(str(raw))
        for name in _DECIMAL_FIELDS:
            raw = kwargs.get(name)
            if raw is not None:
                kwargs[name] = money(raw)
        if "collection_activity_dates" in kwargs:
            kwargs["collection_activity_dates"] = tuple(
                dt.date.fromisoformat(str(item))
                for item in kwargs["collection_activity_dates"]
            )
        return cls(**kwargs)


@dataclass(frozen=True)
class FdcpaAuditResult:
    """Blocking violations and non-blocking warnings for one notice."""

    violations: tuple[AuditViolation, ...] = ()
    warnings: tuple[AuditViolation, ...] = ()
    applied: bool = True

    @property
    def passed(self) -> bool:
        return not self.violations


def _present(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _violation(rule_id: str, citation: str, severity: str, message: str) -> AuditViolation:
    return AuditViolation(rule_id=rule_id, citation=citation, severity=severity, message=message)


def audit_validation_notice(notice: ValidationNotice) -> FdcpaAuditResult:
    """Check a validation notice against § 1006.34(c) elements and safe-harbor items."""
    if notice.collector_type is not TRACK_A:
        return FdcpaAuditResult(applied=False)

    violations: list[AuditViolation] = []
    warnings: list[AuditViolation] = []

    if not notice.has_mini_miranda:
        violations.append(_violation(
            "REGF-MINI-MIRANDA",
            "15 U.S.C. § 1692e(11) / 12 CFR § 1006.34(c)(1)",
            "HIGH",
            "Notice is missing the debt-collector communication statement.",
        ))
    if not _present(notice.collector_name) or not _present(notice.collector_address):
        violations.append(_violation(
            "REGF-COLLECTOR-IDENTIFICATION",
            "12 CFR § 1006.34(c)(2)(i)",
            "HIGH",
            "Notice is missing the collector name or mailing address.",
        ))
    if not _present(notice.consumer_name) or not _present(notice.consumer_address):
        violations.append(_violation(
            "REGF-CONSUMER-IDENTIFICATION",
            "12 CFR § 1006.34(c)(2)(ii)",
            "HIGH",
            "Notice is missing the consumer name or address.",
        ))
    if not notice.has_validation_info_address:
        violations.append(_violation(
            "REGF-VALIDATION-ADDRESS",
            "12 CFR § 1006.34(c)(2)(i)",
            "HIGH",
            "Notice is missing the address for disputes and verification requests.",
        ))
    if not _present(notice.current_creditor_name):
        violations.append(_violation(
            "REGF-CURRENT-CREDITOR",
            "12 CFR § 1006.34(c)(2)(iii)",
            "HIGH",
            "Notice is missing the current creditor name.",
        ))
    if not notice.current_creditor_is_original and not _present(
        notice.original_creditor_name
    ):
        violations.append(_violation(
            "REGF-ORIGINAL-CREDITOR",
            "12 CFR § 1006.34(c)(2)(v)",
            "HIGH",
            "Notice is missing the original creditor name.",
        ))

    if notice.itemization_date is None:
        violations.append(_violation(
            "REGF-ITEMIZATION-DATE",
            "12 CFR § 1006.34(c)(2)(vi)-(vii)",
            "HIGH",
            "Notice is missing an itemization reference date.",
        ))
    elif notice.itemization_anchor is None:
        warnings.append(_violation(
            "REGF-ITEMIZATION-ANCHOR-AMBIGUOUS",
            "12 CFR § 1006.34(c)(2)(vi)",
            "LOW",
            "Itemization date is present but its anchor type is ambiguous.",
        ))
    elif notice.itemization_anchor not in ITEMIZATION_ANCHORS:
        violations.append(_violation(
            "REGF-ITEMIZATION-ANCHOR",
            "12 CFR § 1006.34(c)(2)(vi)",
            "HIGH",
            "Itemization anchor is not one of the five statutory reference dates.",
        ))

    if notice.amount is None:
        violations.append(_violation(
            "REGF-ITEMIZATION-AMOUNT",
            "12 CFR § 1006.34(c)(2)(vii)",
            "HIGH",
            "Notice is missing the itemization-date balance.",
        ))

    itemization_values = (
        notice.post_itemization_interest,
        notice.post_itemization_fees,
        notice.post_itemization_payments,
        notice.post_itemization_credits,
        notice.current_balance,
    )
    if any(value is None for value in itemization_values):
        violations.append(_violation(
            "REGF-ITEMIZATION-TABLE",
            "12 CFR § 1006.34(c)(2)(viii)",
            "HIGH",
            "Notice is missing itemized interest, fees, payments, credits, or current balance.",
        ))
    elif notice.amount is not None:
        reconciled = (
            notice.amount
            + notice.post_itemization_interest
            + notice.post_itemization_fees
            - notice.post_itemization_payments
            - notice.post_itemization_credits
        )
        if money(reconciled) != notice.current_balance:
            violations.append(_violation(
                "REGF-ITEMIZATION-RECONCILIATION",
                "12 CFR § 1006.34(c)(2)(viii)",
                "MEDIUM",
                "Itemization does not reconcile to the stated current balance.",
            ))

    if not notice.has_30_day_assumed_valid:
        violations.append(_violation(
            "REGF-30-DAY-VALIDITY",
            "15 U.S.C. § 1692g(a)(3) / 12 CFR § 1006.34(c)(3)(i)",
            "HIGH",
            "Notice is missing the 30-day dispute right and assumed-valid statement.",
        ))
    if not notice.has_verification_right:
        violations.append(_violation(
            "REGF-VERIFICATION-RIGHT",
            "15 U.S.C. § 1692g(a)(4) / 12 CFR § 1006.34(c)(3)(ii)",
            "HIGH",
            "Notice is missing the written-verification right.",
        ))
    if not notice.has_original_creditor_right:
        violations.append(_violation(
            "REGF-ORIGINAL-CREDITOR-RIGHT",
            "15 U.S.C. § 1692g(a)(5) / 12 CFR § 1006.34(c)(3)(iii)",
            "HIGH",
            "Notice is missing the original-creditor request right.",
        ))
    if _present(notice.overshadowing_language):
        violations.append(_violation(
            "REGF-OVERSHADOWING",
            "15 U.S.C. § 1692g(b)",
            "CRITICAL",
            "Payment demand or adverse-action language may overshadow dispute rights.",
        ))
    if not notice.has_cfpb_reference:
        warnings.append(_violation(
            "REGF-CFPB-REFERENCE",
            "12 CFR § 1006.34(c)(3)(iv)",
            "LOW",
            "Notice is missing the CFPB consumer-information reference.",
        ))
    if not notice.has_response_prompts:
        warnings.append(_violation(
            "REGF-RESPONSE-PROMPTS",
            "12 CFR § 1006.34(c)(4) / (d)(2)",
            "LOW",
            "Notice is missing the tear-off or checkbox response prompts (safe harbor).",
        ))

    return FdcpaAuditResult(
        violations=tuple(violations), warnings=tuple(warnings), applied=True
    )


@dataclass(frozen=True)
class DisputeWindowResult:
    """30-day validation window, cease-collection state, and breaches."""

    window_end: dt.date | None = None
    basis: str | None = None
    presumed_receipt_date: dt.date | None = None
    cease_collection_active: bool = False
    collection_breaches: tuple[dt.date, ...] = ()
    violations: tuple[AuditViolation, ...] = ()
    warnings: tuple[str, ...] = ()
    applied: bool = True


def evaluate_dispute_window(notice: ValidationNotice) -> DisputeWindowResult:
    """Anchor the 30-day window and evaluate § 1692g(b) collection activity."""
    if notice.collector_type is not TRACK_A:
        return DisputeWindowResult(applied=False)

    warnings: list[str] = []
    presumed_receipt: dt.date | None = None
    if notice.receipt_date is not None:
        window_end = notice.receipt_date + dt.timedelta(days=WINDOW_DAYS)
        basis = "receipt_date"
    elif notice.notice_date is not None:
        presumed_receipt = add_business_days(
            notice.notice_date, MAILING_PRESUMPTION_BUSINESS_DAYS
        )
        window_end = presumed_receipt + dt.timedelta(days=WINDOW_DAYS)
        basis = "presumed_receipt_5_business_days"
        warnings.append(
            "Receipt date absent; window anchored on the five-business-day mailing presumption."
        )
    else:
        return DisputeWindowResult(
            warnings=("No receipt_date or notice_date; cannot compute the validation window.",),
            applied=True,
        )

    breaches: list[dt.date] = []
    violations: list[AuditViolation] = []
    cease_active = False

    if notice.written_dispute_date is not None:
        if notice.written_dispute_date <= window_end:
            if notice.verification_mailed_date is None:
                cease_active = True
            elif notice.verification_mailed_date < notice.written_dispute_date:
                warnings.append(
                    "verification_mailed_date precedes written_dispute_date."
                )
            for activity_date in notice.collection_activity_dates:
                after_dispute = activity_date > notice.written_dispute_date
                before_verification = (
                    notice.verification_mailed_date is None
                    or activity_date < notice.verification_mailed_date
                )
                if after_dispute and before_verification:
                    breaches.append(activity_date)
        else:
            warnings.append(
                "Written dispute was received after the 30-day window; no cease-collection state."
            )

    for breach in sorted(set(breaches)):
        violations.append(_violation(
            "FDCPA-CEASE-COLLECTION",
            "15 U.S.C. § 1692g(b)",
            "HIGH",
            f"Collection activity on {breach.isoformat()} after a timely written dispute.",
        ))

    return DisputeWindowResult(
        window_end=window_end,
        basis=basis,
        presumed_receipt_date=presumed_receipt,
        cease_collection_active=cease_active,
        collection_breaches=tuple(sorted(set(breaches))),
        violations=tuple(violations),
        warnings=tuple(warnings),
        applied=True,
    )


class RegFValidationRule:
    """AuditRule adapter for § 1006.34 validation-notice elements (Track A only)."""

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        if record.collector_type is not TRACK_A:
            return None
        notice = getattr(record, "validation_notice", None)
        if not isinstance(notice, ValidationNotice):
            return None
        result = audit_validation_notice(notice)
        return result.violations[0] if result.violations else None


class DisputeWindowRule:
    """AuditRule adapter for the 30-day window and § 1692g(b) (Track A only)."""

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        if record.collector_type is not TRACK_A:
            return None
        notice = getattr(record, "validation_notice", None)
        if not isinstance(notice, ValidationNotice):
            return None
        result = evaluate_dispute_window(notice)
        return result.violations[0] if result.violations else None
