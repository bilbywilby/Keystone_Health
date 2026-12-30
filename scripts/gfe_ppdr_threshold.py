"""Deterministic 45 CFR 149.620 GFE PPDR threshold + 120-day filing-window evaluator (stdlib-only).

Evaluates "substantially in excess" (>= $400.00 / 40000 cents) per provider/facility.
Does not pool unrelated providers. No floats.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

GFE_PPDR_THRESHOLD_CENTS = 40000  # 45 CFR 149.620(a)(2)(ii)
GFE_PPDR_FILING_WINDOW_DAYS = 120  # 45 CFR 149.620(b)(1)(i)


def _cents(v: Any, field: str) -> int:
    if isinstance(v, bool):
        raise ValueError(f"{field} must not be boolean")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip():
        s = v.strip()
        if "." in s:
            return int((Decimal(s) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return int(s)
    raise ValueError(f"{field} must be integer cents or decimal string")


def _parse_iso_date(value: str | date, field_name: str) -> date:
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    parsed = date.fromisoformat(raw)
    if parsed.isoformat() != raw:
        raise ValueError(f"Invalid ISO date for {field_name}: {value!r}")
    return parsed


def evaluate_gfe_ppdr_threshold(
    *,
    claim_lines: List[Dict[str, Any]],
    gfe_items: List[Dict[str, Any]],
    threshold_cents: int = GFE_PPDR_THRESHOLD_CENTS,
    initial_bill_date: str | date | None = None,
    evaluation_date: str | date | None = None,
    filing_window_days: int = GFE_PPDR_FILING_WINDOW_DAYS,
) -> Dict[str, Any]:
    if isinstance(threshold_cents, bool) or not isinstance(threshold_cents, int):
        raise ValueError("threshold_cents must be an integer")
    if threshold_cents < 0:
        raise ValueError("threshold_cents must be non-negative")
    if isinstance(filing_window_days, bool) or not isinstance(filing_window_days, int):
        raise ValueError("filing_window_days must be an integer")
    if filing_window_days < 0:
        raise ValueError("filing_window_days must be non-negative")

    eval_day = _parse_iso_date(evaluation_date, "evaluation_date") if evaluation_date is not None else None
    default_bill_day = _parse_iso_date(initial_bill_date, "initial_bill_date") if initial_bill_date is not None else None

    gfe_totals: Dict[str, int] = {}
    gfe_cpts: Dict[str, set] = {}
    provider_bill_days: Dict[str, date] = {}
    for idx, item in enumerate(gfe_items):
        if not isinstance(item, dict):
            raise ValueError(f"gfe_items[{idx}] must be an object")
        provider = str(item.get("provider_id") or item.get("npi") or "default_provider").strip() or "default_provider"
        cpt = str(item.get("cpt_code") or item.get("code") or item.get("cpt") or item.get("hcpcs") or item.get("cpt_hcpcs") or "").strip().upper()
        if not cpt:
            raise ValueError(f"gfe_items[{idx}] missing code/cpt_code")
        amount = item.get("estimated_cents", item.get("estimated_amount", item.get("estimated_amount_usd", item.get("amount_cents", None))))
        if amount is None:
            raise ValueError(f"gfe_items[{idx}] missing estimated amount")
        cents = _cents(amount, "gfe.estimated")
        gfe_totals[provider] = gfe_totals.get(provider, 0) + cents
        gfe_cpts.setdefault(provider, set()).add(cpt)
        if item.get("initial_bill_date"):
            bill_day = _parse_iso_date(item["initial_bill_date"], "initial_bill_date")
            prev = provider_bill_days.get(provider)
            provider_bill_days[provider] = bill_day if prev is None else min(prev, bill_day)

    billed_totals: Dict[str, int] = {}
    for idx, line in enumerate(claim_lines):
        if not isinstance(line, dict):
            raise ValueError(f"claim_lines[{idx}] must be an object")
        provider = str(line.get("provider_id") or line.get("npi") or "default_provider").strip() or "default_provider"
        cpt = str(line.get("cpt_code") or line.get("code") or line.get("cpt") or line.get("hcpcs") or line.get("cpt_hcpcs") or "").strip().upper()
        if line.get("initial_bill_date"):
            bill_day = _parse_iso_date(line["initial_bill_date"], "initial_bill_date")
            prev = provider_bill_days.get(provider)
            provider_bill_days[provider] = bill_day if prev is None else min(prev, bill_day)
        if provider in gfe_cpts and cpt in gfe_cpts[provider]:
            cents = _cents(line.get("billed_cents", line.get("billed_amount", line.get("billed_amount_usd", line.get("charged_cents", 0)))), "claim.billed")
            billed_totals[provider] = billed_totals.get(provider, 0) + cents

    providers: Dict[str, Dict[str, Any]] = {}
    eligible_providers: List[str] = []
    timely_providers: List[str] = []
    total_gfe = 0
    total_billed = 0
    for provider in sorted(gfe_totals.keys()):
        gfe_cents = gfe_totals[provider]
        billed_cents = billed_totals.get(provider, 0)
        delta = billed_cents - gfe_cents
        threshold_met = delta >= threshold_cents

        bill_day = provider_bill_days.get(provider, default_bill_day)
        if bill_day is not None:
            deadline_day = bill_day + timedelta(days=filing_window_days)
            if eval_day is not None:
                days_elapsed = (eval_day - bill_day).days
                days_remaining = (deadline_day - eval_day).days
                within_window = eval_day <= deadline_day
                window_status = "WITHIN_WINDOW" if within_window else "EXPIRED"
            else:
                days_elapsed = None
                days_remaining = None
                within_window = None
                window_status = "DEADLINE_ONLY"
            deadline_iso = deadline_day.isoformat()
            bill_date_iso = bill_day.isoformat()
        else:
            deadline_iso = None
            bill_date_iso = None
            days_elapsed = None
            days_remaining = None
            within_window = None
            window_status = "MISSING_BILL_DATE"

        filing_window = {
            "filing_window_days": filing_window_days,
            "initial_bill_date": bill_date_iso,
            "evaluation_date": eval_day.isoformat() if eval_day else None,
            "filing_deadline_date": deadline_iso,
            "days_elapsed": days_elapsed,
            "days_remaining": days_remaining,
            "within_filing_window": within_window,
            "status": window_status,
        }

        if within_window is True:
            timely_providers.append(provider)
        ppdr_eligible = threshold_met and (within_window is not False)
        if ppdr_eligible:
            eligible_providers.append(provider)

        total_gfe += gfe_cents
        total_billed += billed_cents
        providers[provider] = {
            "gfe_expected_cents": gfe_cents,
            "billed_cents": billed_cents,
            "delta_cents": delta,
            "threshold_cents": threshold_cents,
            "threshold_met": threshold_met,
            "filing_window": filing_window,
            "ppdr_eligible": ppdr_eligible,
        }

    overall_delta = total_billed - total_gfe
    return {
        "statute": "45 CFR 149.620",
        "threshold_cents": threshold_cents,
        "filing_window_days": filing_window_days,
        "evaluation_date": eval_day.isoformat() if eval_day else None,
        "gfe_expected_cents": total_gfe,
        "billed_cents": total_billed,
        "delta_cents": overall_delta,
        "ppdr_eligible": len(eligible_providers) > 0,
        "eligible_providers": eligible_providers,
        "timely_providers": timely_providers,
        "providers": providers,
    }
