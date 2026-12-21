#!/usr/bin/env python3
"""Good Faith Estimate vs. final-bill dispute evaluation under 45 CFR 149.620.

Models the federal Patient-Provider Dispute Resolution (PPDR) eligibility
threshold: billed charges for a provider or facility at least $400.00 above the
Good Faith Estimate total for that same entity.  Comparisons are evaluated per
provider/facility input and never blended across unrelated providers.

All currency is ``Decimal`` quantized to cents with ``ROUND_HALF_UP``.  The
120-calendar-day filing window is surfaced as reference metadata only;
verify eligibility, deadlines, and fee rules before filing.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from collections.abc import Iterable, Sequence

PPDR_THRESHOLD = Decimal("400.00")
CENT = Decimal("0.01")


def to_cents(amount: Decimal | int | str) -> Decimal:
    """Normalize a monetary value to exact two-decimal USD."""
    if isinstance(amount, bool):
        raise TypeError("boolean is not a monetary amount")
    if isinstance(amount, Decimal):
        val = amount
    elif isinstance(amount, int):
        val = Decimal(amount)
    elif isinstance(amount, str):
        cleaned = amount.strip().replace("$", "").replace(",", "")
        if not cleaned:
            raise ValueError("empty monetary string")
        try:
            val = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"invalid monetary string: {amount!r}") from exc
    else:
        raise TypeError(f"Unsupported monetary type: {type(amount).__name__}")

    if not val.is_finite():
        raise ValueError("monetary amount must be finite")
    return val.quantize(CENT, rounding=ROUND_HALF_UP)


def _parse_iso_date(raw: str, field_name: str) -> dt.date:
    if not isinstance(raw, str):
        raise ValueError(f"{field_name} must be an ISO-8601 date string")
    try:
        parsed = dt.date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO-8601 date (YYYY-MM-DD)") from exc
    if parsed.isoformat() != raw:
        raise ValueError(f"{field_name} must be an ISO-8601 date (YYYY-MM-DD)")
    return parsed


@dataclass(frozen=True)
class LineItem:
    code: str
    description: str
    amount: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.code, str):
            raise TypeError("code must be a string")
        if not isinstance(self.description, str):
            raise TypeError("description must be a string")
        object.__setattr__(self, "code", self.code.strip().upper())
        object.__setattr__(self, "amount", to_cents(self.amount))


@dataclass(frozen=True)
class GfeComparisonInput:
    patient_label: str
    provider_name: str
    provider_role: str  # e.g. "convening_provider", "co_provider", "facility"
    gfe_items: Sequence[LineItem]
    billed_items: Sequence[LineItem]
    service_date: str | None = None
    bill_date: str | None = None
    ppdr_filing_window_days: int = 120

    def __post_init__(self) -> None:
        if not isinstance(self.provider_name, str) or not self.provider_name.strip():
            raise ValueError("provider_name is required")
        if not isinstance(self.provider_role, str) or not self.provider_role.strip():
            raise ValueError("provider_role is required")
        if (
            isinstance(self.ppdr_filing_window_days, bool)
            or not isinstance(self.ppdr_filing_window_days, int)
            or self.ppdr_filing_window_days < 1
        ):
            raise ValueError("ppdr_filing_window_days must be a positive integer")


@dataclass(frozen=True)
class GfeAuditVerdict:
    provider_name: str
    provider_role: str
    gfe_total: Decimal
    billed_total: Decimal
    variance_amount: Decimal
    meets_400_threshold: bool
    status: str
    unlisted_billed_items: tuple[LineItem, ...] = field(default_factory=tuple)
    ppdr_filing_window_days: int = 120
    ppdr_deadline: str | None = None
    disclaimer: str = (
        "Informational audit summary only - not legal advice. "
        "Verify eligibility, filing deadlines, and fee rules before submitting."
    )


def evaluate_gfe_dispute(payload: GfeComparisonInput) -> GfeAuditVerdict:
    """Evaluate billed charges against a Good Faith Estimate under the $400 PPDR rule."""
    gfe_total = sum(
        (item.amount for item in payload.gfe_items), Decimal("0.00")
    ).quantize(CENT, rounding=ROUND_HALF_UP)
    billed_total = sum(
        (item.amount for item in payload.billed_items), Decimal("0.00")
    ).quantize(CENT, rounding=ROUND_HALF_UP)

    variance = (billed_total - gfe_total).quantize(CENT, rounding=ROUND_HALF_UP)
    meets_threshold = variance >= PPDR_THRESHOLD

    estimated_codes = {
        item.code.strip().upper() for item in payload.gfe_items if item.code
    }
    unlisted = tuple(
        item
        for item in payload.billed_items
        if item.code.strip().upper() not in estimated_codes
    )

    if meets_threshold:
        status = "PPDR_ELIGIBLE_OVER_400"
    elif variance > Decimal("0.00"):
        status = "VARIANCE_UNDER_400_THRESHOLD"
    else:
        status = "AT_OR_BELOW_GFE"

    anchor = payload.bill_date or payload.service_date
    deadline: str | None = None
    if anchor is not None:
        anchor_date = _parse_iso_date(anchor, "bill_date or service_date")
        deadline = (
            anchor_date + dt.timedelta(days=payload.ppdr_filing_window_days)
        ).isoformat()

    return GfeAuditVerdict(
        provider_name=payload.provider_name,
        provider_role=payload.provider_role,
        gfe_total=gfe_total,
        billed_total=billed_total,
        variance_amount=variance,
        meets_400_threshold=meets_threshold,
        status=status,
        unlisted_billed_items=unlisted,
        ppdr_filing_window_days=payload.ppdr_filing_window_days,
        ppdr_deadline=deadline,
    )


def evaluate_gfe_disputes(
    payloads: Iterable[GfeComparisonInput],
) -> tuple[GfeAuditVerdict, ...]:
    """Evaluate each provider/facility separately, preserving input order."""
    return tuple(evaluate_gfe_dispute(payload) for payload in payloads)


def render_gfe_dispute_letter(
    verdict: GfeAuditVerdict, items: Iterable[LineItem] = ()
) -> str:
    """Render a deterministic dispute/itemization notice draft from a verdict."""
    lines = [
        f"Provider / Facility: {verdict.provider_name} ({verdict.provider_role})",
        f"Audit Status: {verdict.status}",
        f"Good Faith Estimate Total: ${verdict.gfe_total:,.2f}",
        f"Final Billed Total: ${verdict.billed_total:,.2f}",
        f"Net Variance (Billed - GFE): ${verdict.variance_amount:+,.2f}",
        f"At Least $400.00 Over GFE: {'Yes' if verdict.meets_400_threshold else 'No'}",
        f"Federal PPDR Filing Window Reference: {verdict.ppdr_filing_window_days} calendar days",
    ]
    if verdict.ppdr_deadline is not None:
        lines.append(f"Reference PPDR Deadline: {verdict.ppdr_deadline}")
    if verdict.unlisted_billed_items:
        lines.append("Line Items Not Present on GFE:")
        for item in verdict.unlisted_billed_items:
            lines.append(f"  - [{item.code}] {item.description}: ${item.amount:,.2f}")
    extra_items = list(items)
    if extra_items:
        lines.append("Referenced Line Items:")
        for item in extra_items:
            lines.append(f"  - [{item.code}] {item.description}: ${item.amount:,.2f}")
    lines.append(f"Notice: {verdict.disclaimer.strip()}")
    return "\n".join(lines)
