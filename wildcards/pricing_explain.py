"""Decimal ROUND_HALF_UP FMV variance and MAD/IQR/P95 consensus votes (stdlib‑only)."""

from __future__ import annotations

import statistics
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Sequence


def round_half_up(value: float | Decimal, places: int = 2) -> Decimal:
    """Round using M3‑style ROUND_HALF_UP (banker's rounding is the default Python mode)."""
    d = Decimal(str(value))
    quantize_str = "0." + "0" * places
    return d.quantize(Decimal(quantize_str), rounding=ROUND_HALF_UP)


def fmv_variance(values: Sequence[float | Decimal]) -> Decimal:
    """Compute variance of FMV values, returned as a Decimal rounded half‑up."""
    nums = [Decimal(str(v)) for v in values]
    if len(nums) < 2:
        return Decimal("0")
    mean = sum(nums) / Decimal(len(nums))
    var = sum((x - mean) ** 2 for x in nums) / Decimal(len(nums) - 1)
    return round_half_up(float(var), 2)


def mad_iqr_p95(values: Sequence[float | Decimal]) -> dict[str, Decimal]:
    """Return MAD, IQR, and P95 (estimated via sorted list) as Decimals."""
    sorted_vals = sorted([Decimal(str(v)) for v in values])
    n = len(sorted_vals)
    if n == 0:
        return {"mad": Decimal("0"), "iqr": Decimal("0"), "p95": Decimal("0")}
    # MAD about median
    median = (
        sorted_vals[n // 2]
        if n % 2
        else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2
    )
    deviations = [abs(x - median) for x in sorted_vals]
    mad = statistics.median(deviations) if deviations else Decimal("0")
    # IQR
    q1 = sorted_vals[n // 4] if n else Decimal("0")
    q3 = sorted_vals[3 * n // 4] if n else Decimal("0")
    iqr = q3 - q1
    # P95 (approximate index)
    idx = int(0.95 * (n - 1))
    p95 = sorted_vals[idx] if idx < n else sorted_vals[-1]
    return {"mad": round_half_up(float(mad), 4), "iqr": round_half_up(float(iqr), 4), "p95": round_half_up(float(p95), 4)}