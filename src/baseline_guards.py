#!/usr/bin/env python3
"""Multi-detector baseline consensus guards (MAD + IQR + percentile).

Non-parametric detectors resist outlier flooding far better than mean and
standard deviation.  Consensus requires at least two of the three detectors to
agree before a value is treated as a statistical anomaly, and reference
baselines should be frozen per baseline_id/rules_version rather than
recalculated over unverified batches.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import math
import statistics
from typing import Any


def _percentile(sorted_values: list[float], pct: float) -> float:
    """Linear-interpolated percentile on a non-empty sorted list (0.0 <= pct <= 100.0)."""
    if not sorted_values:
        raise ValueError("sorted_values must be non-empty")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    pos = (pct / 100.0) * (len(sorted_values) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_values[lo])
    frac = pos - lo
    return float(sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac)


def _finite_list(values: list[float]) -> list[float]:
    cleaned: list[float] = []
    for raw in values:
        num = float(raw)
        if not math.isfinite(num):
            raise ValueError("baseline values must be finite numbers")
        cleaned.append(num)
    return cleaned


def _finite_value(value: float) -> float:
    num = float(value)
    if not math.isfinite(num):
        raise ValueError("candidate value must be a finite number")
    return num


def is_mad_outlier(
    value: float,
    baseline: list[float],
    *,
    z_threshold: float = 3.5,
    zero_mad_ratio: float = 1.5,
) -> bool:
    """Modified Z-score outlier check using MAD with a safe fallback when MAD is zero."""
    if not baseline:
        return False
    candidate = _finite_value(value)
    clean = _finite_list(baseline)
    median = float(statistics.median(clean))
    abs_devs = sorted(abs(x - median) for x in clean)
    mad = float(statistics.median(abs_devs))
    scaled_mad = 1.4826 * mad
    if scaled_mad > 0.0:
        modified_z = abs(candidate - median) / scaled_mad
        return modified_z > z_threshold
    # Fallback when baseline charges are identical/tight (MAD == 0).
    anchor = max(abs(median), 1e-6)
    return abs(candidate - median) > (zero_mad_ratio * anchor)


def is_iqr_outlier(
    value: float,
    baseline: list[float],
    *,
    multiplier: float = 1.5,
) -> bool:
    """Upper-fence outlier check using Q1/Q3 interquartile range."""
    if len(baseline) < 2:
        return False
    ordered = sorted(float(x) for x in baseline)
    q1 = _percentile(ordered, 25.0)
    q3 = _percentile(ordered, 75.0)
    iqr = q3 - q1
    if iqr > 0.0:
        upper_fence = q3 + multiplier * iqr
        return float(value) > upper_fence
    return (
        float(value) > (q3 * (1.0 + 0.5 * multiplier))
        if q3 > 0.0
        else float(value) > 0.0
    )


def is_percentile_outlier(
    value: float,
    baseline: list[float],
    *,
    upper_percentile: float = 95.0,
    min_ratio_over_percentile: float = 1.25,
) -> bool:
    """Flag values exceeding the reference upper percentile by a minimum ratio."""
    if not baseline:
        return False
    ordered = sorted(float(x) for x in baseline)
    cutoff = _percentile(ordered, upper_percentile)
    val = float(value)
    if cutoff <= 0.0:
        return val > 0.0
    return val > cutoff and (val / cutoff) >= min_ratio_over_percentile


def evaluate_consensus_anomaly(
    value: float,
    baseline: list[float],
    *,
    min_votes: int = 2,
) -> dict[str, Any]:
    """Run MAD, IQR, and percentile checks and require consensus votes for a flag."""
    votes = {
        "mad": is_mad_outlier(value, baseline),
        "iqr": is_iqr_outlier(value, baseline),
        "percentile": is_percentile_outlier(value, baseline),
    }
    vote_count = sum(1 for flagged in votes.values() if flagged)
    return {
        "value": float(value),
        "votes": votes,
        "vote_count": vote_count,
        "is_anomaly": vote_count >= min_votes,
    }
