"""Exact Decimal variance engine for Good Faith Estimates (GFE) vs. claim lines."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from enum import Enum
from typing import Any, Iterable, Mapping

CENT = Decimal("0.01")
PCT_QUANT = Decimal("0.01")
DEFAULT_PPDR_THRESHOLD = Decimal("400.00")


class VarianceStatus(str, Enum):
    MATCHED = "MATCHED"
    UNDER_ESTIMATE = "UNDER_ESTIMATE"
    OVER_ESTIMATE = "OVER_ESTIMATE"
    UNEXPECTED_CLAIM_LINE = "UNEXPECTED_CLAIM_LINE"
    OMITTED_GFE_LINE = "OMITTED_GFE_LINE"


def to_decimal_cents(value: Any, *, field_name: str = "amount") -> Decimal:
    """Convert str/int/Decimal to exact 2-decimal-place Decimal using ROUND_HALF_UP.

    Rejects bool and binary float to prevent IEEE-754 drift.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError(f"{field_name} must be Decimal, int, or str; got {type(value).__name__}")
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"{field_name} must be a finite Decimal")
        raw = value
    elif isinstance(value, int):
        raw = Decimal(value)
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"{field_name} cannot be blank")
        try:
            raw = Decimal(stripped)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid Decimal for {field_name}: {value!r}") from exc
        if not raw.is_finite():
            raise ValueError(f"{field_name} must be finite")
    else:
        raise TypeError(f"{field_name} must be Decimal, int, or str; got {type(value).__name__}")

    return raw.quantize(CENT, rounding=ROUND_HALF_UP)


def _normalize_code(code: str, *, field_name: str) -> str:
    norm = code.strip().upper()
    if not norm:
        raise ValueError(f"{field_name} must be non-empty")
    return norm


def _normalize_modifiers(modifiers: Iterable[str] | None) -> tuple[str, ...]:
    if not modifiers:
        return ()
    cleaned = sorted({m.strip().upper() for m in modifiers if m and m.strip()})
    return tuple(cleaned)


@dataclass(frozen=True)
class EstimateLine:
    provider_npi: str
    code: str
    units: Decimal
    expected_amount: Decimal
    modifiers: tuple[str, ...] = ()
    description: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "provider_npi", _normalize_code(self.provider_npi, field_name="provider_npi"))
        object.__setattr__(self, "code", _normalize_code(self.code, field_name="code"))
        units_dec = to_decimal_cents(self.units, field_name="units")
        if units_dec <= Decimal("0.00"):
            raise ValueError("units must be positive")
        object.__setattr__(self, "units", units_dec)
        object.__setattr__(self, "expected_amount", to_decimal_cents(self.expected_amount, field_name="expected_amount"))
        object.__setattr__(self, "modifiers", _normalize_modifiers(self.modifiers))


@dataclass(frozen=True)
class ClaimLine:
    provider_npi: str
    code: str
    units: Decimal
    billed_amount: Decimal
    modifiers: tuple[str, ...] = ()
    line_id: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "provider_npi", _normalize_code(self.provider_npi, field_name="provider_npi"))
        object.__setattr__(self, "code", _normalize_code(self.code, field_name="code"))
        units_dec = to_decimal_cents(self.units, field_name="units")
        if units_dec <= Decimal("0.00"):
            raise ValueError("units must be positive")
        object.__setattr__(self, "units", units_dec)
        object.__setattr__(self, "billed_amount", to_decimal_cents(self.billed_amount, field_name="billed_amount"))
        object.__setattr__(self, "modifiers", _normalize_modifiers(self.modifiers))


@dataclass(frozen=True)
class LineVariance:
    provider_npi: str
    code: str
    modifiers: tuple[str, ...]
    status: VarianceStatus
    gfe_amount: Decimal
    billed_amount: Decimal
    variance_amount: Decimal  # billed - gfe (positive => over estimate)
    variance_pct: Decimal | None
    gfe_units: Decimal | None
    billed_units: Decimal | None
    line_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_npi": self.provider_npi,
            "code": self.code,
            "modifiers": list(self.modifiers),
            "status": self.status.value,
            "gfe_amount": f"{self.gfe_amount:.2f}",
            "billed_amount": f"{self.billed_amount:.2f}",
            "variance_amount": f"{self.variance_amount:.2f}",
            "variance_pct": f"{self.variance_pct:.2f}" if self.variance_pct is not None else None,
            "gfe_units": f"{self.gfe_units:.2f}" if self.gfe_units is not None else None,
            "billed_units": f"{self.billed_units:.2f}" if self.billed_units is not None else None,
            "line_id": self.line_id,
        }


@dataclass(frozen=True)
class ProviderVarianceSummary:
    provider_npi: str
    gfe_total: Decimal
    billed_total: Decimal
    variance_total: Decimal
    variance_pct: Decimal | None
    ppdr_threshold: Decimal
    ppdr_eligible: bool
    line_count: int
    unexpected_line_count: int
    omitted_line_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_npi": self.provider_npi,
            "gfe_total": f"{self.gfe_total:.2f}",
            "billed_total": f"{self.billed_total:.2f}",
            "variance_total": f"{self.variance_total:.2f}",
            "variance_pct": f"{self.variance_pct:.2f}" if self.variance_pct is not None else None,
            "ppdr_threshold": f"{self.ppdr_threshold:.2f}",
            "ppdr_eligible": self.ppdr_eligible,
            "line_count": self.line_count,
            "unexpected_line_count": self.unexpected_line_count,
            "omitted_line_count": self.omitted_line_count,
        }


@dataclass(frozen=True)
class VarianceReport:
    gfe_total: Decimal
    billed_total: Decimal
    variance_total: Decimal
    variance_pct: Decimal | None
    ppdr_threshold: Decimal
    ppdr_eligible_providers: tuple[str, ...]
    by_provider: dict[str, ProviderVarianceSummary] = field(default_factory=dict)
    lines: tuple[LineVariance, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "gfe_total": f"{self.gfe_total:.2f}",
            "billed_total": f"{self.billed_total:.2f}",
            "variance_total": f"{self.variance_total:.2f}",
            "variance_pct": f"{self.variance_pct:.2f}" if self.variance_pct is not None else None,
            "ppdr_threshold": f"{self.ppdr_threshold:.2f}",
            "ppdr_eligible_providers": list(self.ppdr_eligible_providers),
            "by_provider": {k: v.to_dict() for k, v in self.by_provider.items()},
            "lines": [lv.to_dict() for lv in self.lines],
        }


def _pct_delta(variance: Decimal, base: Decimal) -> Decimal | None:
    if base == Decimal("0.00"):
        return None
    ratio = (variance * Decimal("100")) / base
    return ratio.quantize(PCT_QUANT, rounding=ROUND_HALF_UP)


def compute_gfe_variance(
    estimate_lines: Iterable[EstimateLine],
    claim_lines: Iterable[ClaimLine],
    *,
    ppdr_threshold: Decimal | str | int = DEFAULT_PPDR_THRESHOLD,
    match_modifiers: bool = True,
) -> VarianceReport:
    """Compare GFE lines against claim lines using exact Decimal ROUND_HALF_UP."""
    threshold = to_decimal_cents(ppdr_threshold, field_name="ppdr_threshold")
    if threshold < Decimal("0.00"):
        raise ValueError("ppdr_threshold must be non-negative")

    def key_for(npi: str, code: str, mods: tuple[str, ...]) -> tuple[Any, ...]:
        return (npi, code, mods if match_modifiers else ())

    gfe_buckets: dict[tuple[Any, ...], list[EstimateLine]] = {}
    for est in estimate_lines:
        gfe_buckets.setdefault(key_for(est.provider_npi, est.code, est.modifiers), []).append(est)

    claim_buckets: dict[tuple[Any, ...], list[ClaimLine]] = {}
    for clm in claim_lines:
        claim_buckets.setdefault(key_for(clm.provider_npi, clm.code, clm.modifiers), []).append(clm)

    all_keys = sorted(set(gfe_buckets) | set(claim_buckets))
    line_variances: list[LineVariance] = []

    provider_gfe: dict[str, Decimal] = {}
    provider_billed: dict[str, Decimal] = {}
    provider_counts: dict[str, list[int]] = {}  # [total, unexpected, omitted]

    for key in all_keys:
        ests = gfe_buckets.get(key, [])
        clms = claim_buckets.get(key, [])
        paired = min(len(ests), len(clms))

        for i in range(paired):
            est = ests[i]
            clm = clms[i]
            diff = (clm.billed_amount - est.expected_amount).quantize(CENT, rounding=ROUND_HALF_UP)
            if diff > Decimal("0.00"):
                status = VarianceStatus.OVER_ESTIMATE
            elif diff < Decimal("0.00"):
                status = VarianceStatus.UNDER_ESTIMATE
            else:
                status = VarianceStatus.MATCHED

            lv = LineVariance(
                provider_npi=est.provider_npi,
                code=est.code,
                modifiers=est.modifiers,
                status=status,
                gfe_amount=est.expected_amount,
                billed_amount=clm.billed_amount,
                variance_amount=diff,
                variance_pct=_pct_delta(diff, est.expected_amount),
                gfe_units=est.units,
                billed_units=clm.units,
                line_id=clm.line_id,
            )
            line_variances.append(lv)
            provider_gfe[est.provider_npi] = provider_gfe.get(est.provider_npi, Decimal("0.00")) + est.expected_amount
            provider_billed[est.provider_npi] = provider_billed.get(est.provider_npi, Decimal("0.00")) + clm.billed_amount
            counts = provider_counts.setdefault(est.provider_npi, [0, 0, 0])
            counts[0] += 1

        for clm in clms[paired:]:
            zero = Decimal("0.00")
            lv = LineVariance(
                provider_npi=clm.provider_npi,
                code=clm.code,
                modifiers=clm.modifiers,
                status=VarianceStatus.UNEXPECTED_CLAIM_LINE,
                gfe_amount=zero,
                billed_amount=clm.billed_amount,
                variance_amount=clm.billed_amount,
                variance_pct=None,
                gfe_units=None,
                billed_units=clm.units,
                line_id=clm.line_id,
            )
            line_variances.append(lv)
            provider_gfe[clm.provider_npi] = provider_gfe.get(clm.provider_npi, zero) + zero
            provider_billed[clm.provider_npi] = provider_billed.get(clm.provider_npi, zero) + clm.billed_amount
            counts = provider_counts.setdefault(clm.provider_npi, [0, 0, 0])
            counts[0] += 1
            counts[1] += 1

        for est in ests[paired:]:
            zero = Decimal("0.00")
            neg = (zero - est.expected_amount).quantize(CENT, rounding=ROUND_HALF_UP)
            lv = LineVariance(
                provider_npi=est.provider_npi,
                code=est.code,
                modifiers=est.modifiers,
                status=VarianceStatus.OMITTED_GFE_LINE,
                gfe_amount=est.expected_amount,
                billed_amount=zero,
                variance_amount=neg,
                variance_pct=Decimal("-100.00"),
                gfe_units=est.units,
                billed_units=None,
                line_id="",
            )
            line_variances.append(lv)
            provider_gfe[est.provider_npi] = provider_gfe.get(est.provider_npi, zero) + est.expected_amount
            provider_billed[est.provider_npi] = provider_billed.get(est.provider_npi, zero) + zero
            counts = provider_counts.setdefault(est.provider_npi, [0, 0, 0])
            counts[0] += 1
            counts[2] += 1

    by_provider: dict[str, ProviderVarianceSummary] = {}
    eligible: list[str] = []

    for npi in sorted(provider_gfe):
        g_tot = provider_gfe[npi].quantize(CENT, rounding=ROUND_HALF_UP)
        b_tot = provider_billed[npi].quantize(CENT, rounding=ROUND_HALF_UP)
        v_tot = (b_tot - g_tot).quantize(CENT, rounding=ROUND_HALF_UP)
        is_eligible = v_tot >= threshold
        if is_eligible:
            eligible.append(npi)
        cnt_total, cnt_unexp, cnt_omit = provider_counts[npi]
        by_provider[npi] = ProviderVarianceSummary(
            provider_npi=npi,
            gfe_total=g_tot,
            billed_total=b_tot,
            variance_total=v_tot,
            variance_pct=_pct_delta(v_tot, g_tot),
            ppdr_threshold=threshold,
            ppdr_eligible=is_eligible,
            line_count=cnt_total,
            unexpected_line_count=cnt_unexp,
            omitted_line_count=cnt_omit,
        )

    gfe_total = sum((s.gfe_total for s in by_provider.values()), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)
    billed_total = sum((s.billed_total for s in by_provider.values()), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)
    variance_total = (billed_total - gfe_total).quantize(CENT, rounding=ROUND_HALF_UP)

    return VarianceReport(
        gfe_total=gfe_total,
        billed_total=billed_total,
        variance_total=variance_total,
        variance_pct=_pct_delta(variance_total, gfe_total),
        ppdr_threshold=threshold,
        ppdr_eligible_providers=tuple(eligible),
        by_provider=by_provider,
        lines=tuple(line_variances),
    )


def build_dispute_line_inputs(report: VarianceReport) -> list[dict[str, Any]]:
    """Helper to convert non-matching lines into DisputeLineInput-compatible dicts."""
    out: list[dict[str, Any]] = []
    for lv in report.lines:
        if lv.status == VarianceStatus.MATCHED:
            continue
        out.append(
            {
                "line_id": lv.line_id or f"{lv.provider_npi}:{lv.code}",
                "cpt_hcpcs": lv.code,
                "billed_amount": f"{lv.billed_amount:.2f}",
                "expected_amount": f"{lv.gfe_amount:.2f}",
                "variance_amount": f"{lv.variance_amount:.2f}",
                "variance_status": lv.status.value,
                "ppdr_eligible": lv.provider_npi in report.ppdr_eligible_providers,
            }
        )
    return out
