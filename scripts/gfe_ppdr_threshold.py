"""Deterministic 45 CFR 149.620 GFE PPDR threshold evaluator (stdlib-only).

Evaluates "substantially in excess" (>= $400.00 / 40000 cents) per provider/facility.
Does not pool unrelated providers. No floats.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

GFE_PPDR_THRESHOLD_CENTS = 40000  # 45 CFR 149.620(a)(2)(ii)


def _cents(v: Any, field: str) -> int:
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip():
        s = v.strip()
        if "." in s:
            return int((Decimal(s) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return int(s)
    raise ValueError(f"{field} must be integer cents or decimal string")


def evaluate_gfe_ppdr_threshold(
    *,
    claim_lines: List[Dict[str, Any]],
    gfe_items: List[Dict[str, Any]],
    threshold_cents: int = GFE_PPDR_THRESHOLD_CENTS,
) -> Dict[str, Any]:
    if threshold_cents < 0:
        raise ValueError("threshold_cents must be non-negative")

    gfe_totals: Dict[str, int] = {}
    gfe_cpts: Dict[str, set] = {}
    for item in gfe_items:
        provider = str(item.get("provider_id") or item.get("npi") or "default_provider").strip() or "default_provider"
        cpt = str(item.get("cpt_code") or item.get("code") or "").strip().upper()
        cents = _cents(item.get("estimated_cents", item.get("estimated_amount", 0)), "gfe.estimated")
        gfe_totals[provider] = gfe_totals.get(provider, 0) + cents
        gfe_cpts.setdefault(provider, set()).add(cpt)

    billed_totals: Dict[str, int] = {}
    for line in claim_lines:
        provider = str(line.get("provider_id") or line.get("npi") or "default_provider").strip() or "default_provider"
        cpt = str(line.get("cpt_code") or line.get("code") or "").strip().upper()
        # only count lines scoped to provider's GFE CPTs when GFE exists for provider
        if provider in gfe_cpts and cpt in gfe_cpts[provider]:
            cents = _cents(line.get("billed_cents", line.get("billed_amount", 0)), "claim.billed")
            billed_totals[provider] = billed_totals.get(provider, 0) + cents

    providers: Dict[str, Dict[str, Any]] = {}
    eligible_providers: List[str] = []
    total_gfe = 0
    total_billed = 0
    for provider in sorted(gfe_totals.keys()):
        gfe_cents = gfe_totals[provider]
        billed_cents = billed_totals.get(provider, 0)
        delta = billed_cents - gfe_cents
        eligible = delta >= threshold_cents
        if eligible:
            eligible_providers.append(provider)
        total_gfe += gfe_cents
        total_billed += billed_cents
        providers[provider] = {
            "gfe_expected_cents": gfe_cents,
            "billed_cents": billed_cents,
            "delta_cents": delta,
            "threshold_cents": threshold_cents,
            "ppdr_eligible": eligible,
        }

    overall_delta = total_billed - total_gfe
    return {
        "statute": "45 CFR 149.620",
        "threshold_cents": threshold_cents,
        "gfe_expected_cents": total_gfe,
        "billed_cents": total_billed,
        "delta_cents": overall_delta,
        "ppdr_eligible": len(eligible_providers) > 0,
        "eligible_providers": eligible_providers,
        "providers": providers,
    }
