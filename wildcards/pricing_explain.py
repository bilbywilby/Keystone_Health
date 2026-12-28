"""Decimal ROUND_HALF_UP FMV variance and MAD/IQR/P95 consensus votes (stdlib-only)."""

from __future__ import annotations

import math
import statistics
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Sequence


def _to_decimal(value: float | int | str | Decimal, field: str = "value") -> Decimal:
    try:
        if isinstance(value, float):
            if not math.isfinite(value):
                raise ValueError(f"{field} must be finite")
        d = Decimal(str(value))
    except (InvalidOperation, ValueError) as e:
        raise ValueError(f"{field} is not a valid decimal: {value!r}") from e
    if not d.is_finite():
        raise ValueError(f"{field} must be finite")
    return d


def round_half_up(value: float | Decimal, places: int = 2) -> Decimal:
    """Round using M3-style ROUND_HALF_UP."""
    d = _to_decimal(value)
    if places < 0 or places > 10:
        raise ValueError("places must be 0..10")
    quantize_str = "0." + "0" * places
    return d.quantize(Decimal(quantize_str), rounding=ROUND_HALF_UP)


def fmv_variance(values: Sequence[float | Decimal]) -> Decimal:
    """Compute sample variance of FMV values, returned as a Decimal rounded half-up."""
    nums = [_to_decimal(v, "value") for v in values]
    if len(nums) < 2:
        return Decimal("0")
    mean = sum(nums) / Decimal(len(nums))
    var = sum((x - mean) ** 2 for x in nums) / Decimal(len(nums) - 1)
    return round_half_up(var, 2)


def mad_iqr_p95(values: Sequence[float | Decimal]) -> dict[str, Decimal]:
    """Return MAD, IQR, and P95 (estimated via sorted list) as Decimals."""
    sorted_vals = sorted(_to_decimal(v, "value") for v in values)
    n = len(sorted_vals)
    if n == 0:
        return {"mad": Decimal("0"), "iqr": Decimal("0"), "p95": Decimal("0")}
    median = (
        sorted_vals[n // 2]
        if n % 2
        else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2
    )
    deviations = [abs(x - median) for x in sorted_vals]
    mad = statistics.median(deviations) if deviations else Decimal("0")
    q1 = sorted_vals[n // 4]
    q3 = sorted_vals[(3 * n) // 4]
    iqr = q3 - q1
    idx = max(0, min(n - 1, int(0.95 * (n - 1))))
    p95 = sorted_vals[idx]
    return {
        "mad": round_half_up(mad, 4),
        "iqr": round_half_up(iqr, 4),
        "p95": round_half_up(p95, 4),
    }


def provenance_label(has_locality: bool, has_contract_term: bool, has_source_ref: bool) -> str:
    """Label price outputs so point estimates are never mistaken for verified facts."""
    if has_locality and has_contract_term and has_source_ref:
        return "VERIFIED"
    if not has_locality:
        return "MISSING_LOCALITY"
    if not has_contract_term:
        return "UNVERIFIED_CONTRACT_TERM"
    return "UNVERIFIED_SOURCE_REF"


def variance_band(values: Sequence[float | Decimal]) -> dict[str, object]:
    """Return robust band (median/MAD/IQR/P95/min/max) plus sample variance.

    Never a single point only. Returns NO_DATA for empty input.
    """
    nums = [_to_decimal(v, "value") for v in values]
    if not nums:
        return {"status": "NO_DATA", "count": 0, "warnings": ["no_values"]}
    sorted_vals = sorted(nums)
    n = len(sorted_vals)
    med = (sorted_vals[n // 2] if n % 2 else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2)
    stats = mad_iqr_p95(nums)
    warnings = []
    if any(v < 0 for v in nums):
        warnings.append("negative_values_present")
    if n < 3:
        warnings.append("small_sample_lt_3")
    band = {
        "status": "OK",
        "count": n,
        "min": round_half_up(sorted_vals[0], 4),
        "median": round_half_up(med, 4),
        "max": round_half_up(sorted_vals[-1], 4),
        "sample_variance": fmv_variance(nums),
        **stats,
        "warnings": warnings,
    }
    return band
