"""Deterministic claim flagging helpers (stdlib-only, no legal conclusions).

Flags are review signals based on numeric ratios. Thresholds are configurable.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ClaimFlag:
    code: str
    severity: str  # info|warn|review
    message: str
    value: float | int | None = None
    threshold: float | int | None = None


def _pct(num: int, den: int) -> float | None:
    if den == 0:
        return None
    return num / den


def flag_claim_amounts(
    *,
    billed_cents: int,
    allowed_cents: int,
    paid_cents: int,
    patient_resp_cents: int,
    high_oop_pct: float = 0.50,
    low_allowed_ratio: float = 0.50,
) -> list[ClaimFlag]:
    """Return review flags for a claim's amount relationships.

    All amounts are integer cents. Thresholds are ratios (0..1).
    """
    for name, v in [
        ("billed_cents", billed_cents),
        ("allowed_cents", allowed_cents),
        ("paid_cents", paid_cents),
        ("patient_resp_cents", patient_resp_cents),
    ]:
        if not isinstance(v, int) or isinstance(v, bool):
            raise TypeError(f"{name} must be int cents")
        if v < 0:
            raise ValueError(f"{name} must be >= 0")

    flags: list[ClaimFlag] = []

    oop_pct = _pct(patient_resp_cents, billed_cents)
    if oop_pct is None:
        if patient_resp_cents > 0:
            flags.append(ClaimFlag("OUT_OF_POCKET_UNVERIFIABLE", "review", "Patient responsibility present but billed is zero", patient_resp_cents, None))
    elif oop_pct >= high_oop_pct and patient_resp_cents > 0:
        flags.append(ClaimFlag("HIGH_OUT_OF_POCKET_PCT", "review", "Patient responsibility is high relative to billed amount", round(oop_pct, 6), high_oop_pct))

    if allowed_cents > 0 and paid_cents < allowed_cents:
        flags.append(ClaimFlag("PAYER_REDUCED", "review", "Payer paid less than allowed amount", paid_cents, allowed_cents))

    allowed_ratio = _pct(allowed_cents, billed_cents)
    if allowed_ratio is None:
        if allowed_cents > 0:
            flags.append(ClaimFlag("LOW_ALLOWED_RATIO_UNVERIFIABLE", "review", "Allowed amount present but billed is zero", allowed_cents, None))
    elif allowed_ratio < low_allowed_ratio and billed_cents > 0:
        flags.append(ClaimFlag("LOW_ALLOWED_RATIO", "review", "Allowed amount is low relative to billed amount", round(allowed_ratio, 6), low_allowed_ratio))

    return flags


def summarize_flags(flags: list[ClaimFlag]) -> dict[str, Any]:
    return {
        "flag_count": len(flags),
        "codes": [f.code for f in flags],
        "flags": [f.__dict__ for f in flags],
    }

# --- Audit-engine integration (Keystone_Health layout) ---
def _to_cents(amount: Any) -> int:
    # Accept int cents or Decimal dollars-like values.
    if isinstance(amount, bool):
        raise TypeError("amount must not be bool")
    if isinstance(amount, int):
        return amount
    try:
        # Decimal dollars -> cents
        from decimal import Decimal, ROUND_HALF_UP
        if isinstance(amount, Decimal):
            return int((amount * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except Exception:
        pass
    if isinstance(amount, float):
        raise TypeError("float amounts not allowed; use int cents or Decimal")
    raise TypeError(f"unsupported amount type: {type(amount)!r}")


def _get_amount(obj: Any, *names: str) -> Any:
    for name in names:
        if isinstance(obj, dict):
            if name in obj: return obj[name]
        else:
            v = getattr(obj, name, None)
            if v is not None: return v
    return None


def amount_flags_for_record(record: Any, *, high_oop_pct: float = 0.50, low_allowed_ratio: float = 0.50) -> list[ClaimFlag]:
    """Best-effort extraction from a record-like object (supports nested billing)."""
    billing = _get_amount(record, "billing")
    src = billing if billing is not None else record
    billed = _to_cents(_get_amount(src, "billed_amount", "billed_cents") or 0)
    allowed = _get_amount(src, "allowed_amount", "allowed_cents")
    if allowed is None and billing is not record:
        allowed = _get_amount(record, "allowed_amount", "allowed_cents")
    paid = _to_cents(_get_amount(src, "paid_amount", "paid_cents") or 0)
    patient = _to_cents(_get_amount(src, "patient_responsibility", "patient_resp_cents", "patient_responsibility_cents") or 0)
    if allowed is None:
        # Without allowed amount, only evaluate OOP vs billed.
        flags = []
        oop_pct = _pct(patient, billed)
        if oop_pct is None:
            if patient > 0:
                flags.append(ClaimFlag("OUT_OF_POCKET_UNVERIFIABLE", "review", "Patient responsibility present but billed is zero", patient, None))
        elif oop_pct >= high_oop_pct and patient > 0:
            flags.append(ClaimFlag("HIGH_OUT_OF_POCKET_PCT", "review", "Patient responsibility is high relative to billed amount", round(oop_pct, 6), high_oop_pct))
        return flags
    allowed_cents = _to_cents(allowed)
    return flag_claim_amounts(
        billed_cents=billed,
        allowed_cents=allowed_cents,
        paid_cents=paid,
        patient_resp_cents=patient,
        high_oop_pct=high_oop_pct,
        low_allowed_ratio=low_allowed_ratio,
    )
