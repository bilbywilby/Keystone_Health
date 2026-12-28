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
    """Return robust band (median/MAD/IQR/P95) plus sample variance; never a single point only."""
    nums = [Decimal(str(v)) for v in values]
    if not nums:
        return {"status": "NO_DATA"}
    sorted_vals = sorted(nums)
    n = len(sorted_vals)
    med = (sorted_vals[n//2] if n % 2 else (sorted_vals[n//2-1] + sorted_vals[n//2]) / 2)
    stats = mad_iqr_p95(nums)
    return {
        "status": "OK",
        "count": n,
        "median": round_half_up(float(med), 4),
        "sample_variance": fmv_variance(nums),
        **stats,
    }