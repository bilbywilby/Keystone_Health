#!/usr/bin/env python3
"""Factual debt-validation letter generator for third-party collectors.

Renders a non-advisory written dispute and verification request under
15 U.S.C. § 1692g(b) and 12 CFR § 1006.34.  The letter does not threaten
litigation, does not acknowledge the debt, and reserves the statute of
limitations.  It is checked with the repository's legal-language linter.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from src.fdcpa_rules import ValidationNotice
from src.legal_language import Finding, lint


def _money(value: Decimal | None) -> str:
    return f"${value:,.2f}" if value is not None else "[not stated]"


def _date(value: dt.date | None) -> str:
    return value.isoformat() if value is not None else "not provided"


def render_debt_validation_letter(
    notice: ValidationNotice,
    *,
    reference_id: str = "",
    letter_date: dt.date | None = None,
    dispute_date: dt.date | None = None,
) -> str:
    """Render a deterministic written-dispute and verification-request letter."""
    effective_letter_date = letter_date or dispute_date or dt.date.today()
    lines = [
        effective_letter_date.isoformat(),
        "",
        "Via certified mail, return receipt requested",
        "",
        f"Collector: {notice.collector_name or '[not stated]'}",
        notice.collector_address or "[address not stated]",
        "",
        f"Consumer: {notice.consumer_name or '[not stated]'}",
        notice.consumer_address or "[address not stated]",
        "",
        f"Reference / Account ID: {reference_id or '[not provided]'}",
        f"Notice Date: {_date(notice.notice_date)}",
        f"Receipt Date: {_date(notice.receipt_date)}",
        f"Current Creditor: {notice.current_creditor_name or '[not stated]'}",
        f"Original Creditor: {notice.original_creditor_name or '[not stated]'}",
        "",
        "Re: Written dispute and request for verification under 15 U.S.C. § 1692g(b)",
        "",
        f"Dear {notice.collector_name or 'Sir or Madam'}:",
        "",
        "I am writing to dispute the above-referenced debt and to request verification "
        "under 15 U.S.C. § 1692g(b) and 12 CFR § 1006.34. I do not acknowledge that I "
        "owe this debt.",
        "",
        "Please provide the following:",
        "  1. An itemized accounting from the itemization date "
        f"({_date(notice.itemization_date)}) showing the principal, interest, fees, "
        f"payments, and credits that make up the balance of {_money(notice.amount)}.",
        "  2. Documentation showing that your organization owns the debt or has "
        "authority to collect it, including any assignment or chain-of-title records.",
        "  3. The name and address of the original creditor, as requested under "
        "15 U.S.C. § 1692g(a)(5).",
        "",
        "Until you mail the requested verification, please cease all collection "
        "activity and any furnishing of this debt to consumer reporting agencies, as "
        "required by 15 U.S.C. § 1692g(b).",
        "",
        "This letter does not acknowledge the validity of the debt and does not "
        "restart any statute of limitations, including the four-year period under "
        "42 Pa.C.S. § 5525(a).",
        "",
        "Sincerely,",
        "",
        notice.consumer_name or "[consumer name]",
    ]
    return "\n".join(lines) + "\n"


def lint_letter(text: str) -> list[Finding]:
    """Return blocking legal-language findings for a rendered letter.

    Disclosure-control suppression applies to aggregate tables, not to a
    single-letter text artifact, so only the language gate is applied here.
    """
    return [finding for finding in lint(text) if finding.severity == "error"]
