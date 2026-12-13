#!/usr/bin/env python3
"""Issuer-level remittance analytics for strategic CARCs and overturn rates.

Aggregates remittance rows per issuer, computes strategic/vague CARC share and
appeal overturn rate with exact ``Decimal`` arithmetic, and correlates the two
across issuers.  Zero denominators return ``Decimal("0")``; zero-variance or
single-issuer cohorts return ``None`` for correlation.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

STRATEGIC_CARC_CODES: frozenset[str] = frozenset(
    {"OA-99", "CO-99", "CO-96", "PR-204", "CO-16", "CO-11", "CO-4"}
)
STRATEGIC_OR_VAGUE_CODES = STRATEGIC_CARC_CODES
OVERTURN_BENCHMARK: Decimal = Decimal("0.41")


def _to_decimal(value: Decimal | int | str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"Invalid numeric value: {value!r}")
    if isinstance(value, Decimal):
        parsed = value
    else:
        try:
            parsed = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"Invalid numeric value: {value!r}") from exc
    if not parsed.is_finite():
        raise ValueError(f"Invalid numeric value: {value!r}")
    return parsed


@dataclass(frozen=True)
class IssuerRemittanceSummary:
    issuer_id: str
    state: str
    total_remittances: int
    strategic_carc_count: int
    appealed_count: int
    overturned_count: int
    resolved_appeals: int | None = None

    def __post_init__(self) -> None:
        issuer = str(self.issuer_id).strip()
        if not issuer:
            raise ValueError("issuer_id must be non-empty")
        object.__setattr__(self, "issuer_id", issuer)
        object.__setattr__(self, "state", str(self.state).strip().upper() or "PA")
        for field_name, value in (
            ("total_remittances", self.total_remittances),
            ("strategic_carc_count", self.strategic_carc_count),
            ("appealed_count", self.appealed_count),
            ("overturned_count", self.overturned_count),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{field_name} must be a non-negative integer")
        if self.strategic_carc_count > self.total_remittances:
            raise ValueError("strategic_carc_count cannot exceed total_remittances")
        if self.overturned_count > self.appealed_count:
            raise ValueError("overturned_count cannot exceed appealed_count")
        if self.appealed_count > self.total_remittances:
            raise ValueError("appealed_count cannot exceed total_remittances")
        if self.resolved_appeals is not None:
            if (
                isinstance(self.resolved_appeals, bool)
                or not isinstance(self.resolved_appeals, int)
                or self.resolved_appeals < 0
            ):
                raise ValueError("resolved_appeals must be a non-negative integer")
            if self.resolved_appeals > self.appealed_count:
                raise ValueError("resolved_appeals cannot exceed appealed_count")
            if self.overturned_count > self.resolved_appeals:
                raise ValueError("overturned_count cannot exceed resolved_appeals")

    @property
    def vague_share_status(self) -> str:
        return "no_remittances" if self.total_remittances == 0 else "ok"

    @property
    def overturn_rate_status(self) -> str:
        if self.appealed_count == 0:
            return "zero_appeals"
        denominator = (
            self.resolved_appeals
            if self.resolved_appeals is not None
            else self.appealed_count
        )
        if denominator == 0:
            return "pending_only"
        return "ok"

    @property
    def vague_share(self) -> Decimal:
        if self.total_remittances == 0:
            return Decimal("0")
        return Decimal(self.strategic_carc_count) / Decimal(self.total_remittances)

    def strategic_carc_share(
        self, codes: frozenset[str] = STRATEGIC_CARC_CODES
    ) -> Decimal:
        """Compatibility alias: this summary already stores the strategic count."""
        return self.vague_share

    @property
    def overturn_rate(self) -> Decimal:
        denominator = (
            self.resolved_appeals
            if self.resolved_appeals is not None
            else self.appealed_count
        )
        if denominator == 0:
            return Decimal("0")
        return Decimal(self.overturned_count) / Decimal(denominator)


def normalize_carc_token(raw_code: str) -> str:
    return "".join(str(raw_code).strip().upper().split())


def aggregate_remittance_rows(
    rows: list[dict[str, object]],
    *,
    strategic_codes: frozenset[str] = STRATEGIC_CARC_CODES,
) -> list[IssuerRemittanceSummary]:
    """Aggregate raw issuer remittance rows into per-issuer summary records."""
    grouped: dict[tuple[str, str], list[int]] = {}
    # bucket: [total_remittances, strategic_carc_count, appealed_count, overturned_count]
    for row in rows:
        issuer_id = str(row.get("issuer_id", "")).strip()
        state = str(row.get("state", "PA")).strip().upper() or "PA"
        if not issuer_id:
            raise ValueError("Row missing issuer_id")

        raw_line_count = row.get("line_count", 1)
        if isinstance(raw_line_count, bool):
            raise ValueError("line_count must be a non-negative integer")
        line_count = int(raw_line_count)  # type: ignore[arg-type]
        if line_count < 0:
            raise ValueError("line_count must be non-negative")

        carc_code = normalize_carc_token(str(row.get("carc_code", "")))
        is_strategic = carc_code in strategic_codes
        appealed = 1 if bool(row.get("appealed", False)) else 0
        overturned = 1 if bool(row.get("overturned", False)) else 0
        if overturned and not appealed:
            appealed = 1

        key = (issuer_id, state)
        grouped.setdefault(key, [0, 0, 0, 0])
        grouped[key][0] += line_count
        if is_strategic:
            grouped[key][1] += line_count
        grouped[key][2] += appealed
        grouped[key][3] += overturned

    return [
        IssuerRemittanceSummary(
            issuer_id=issuer_id,
            state=state,
            total_remittances=counts[0],
            strategic_carc_count=counts[1],
            appealed_count=counts[2],
            overturned_count=counts[3],
        )
        for (issuer_id, state), counts in sorted(grouped.items())
    ]


def compute_pearson_correlation(
    xs: list[Decimal | int | str],
    ys: list[Decimal | int | str],
) -> Decimal | None:
    """Pearson correlation with Decimal accumulators, or None when undefined."""
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    x_vals = [_to_decimal(value) for value in xs]
    y_vals = [_to_decimal(value) for value in ys]
    n = Decimal(len(x_vals))

    mean_x = sum(x_vals, Decimal("0")) / n
    mean_y = sum(y_vals, Decimal("0")) / n

    cov = sum(
        ((x - mean_x) * (y - mean_y) for x, y in zip(x_vals, y_vals)),
        Decimal("0"),
    )
    var_x = sum(((x - mean_x) ** 2 for x in x_vals), Decimal("0"))
    var_y = sum(((y - mean_y) ** 2 for y in y_vals), Decimal("0"))

    if var_x <= Decimal("0") or var_y <= Decimal("0"):
        return None
    denominator = _to_decimal(math.sqrt(float(var_x * var_y)))
    if denominator == Decimal("0"):
        return None
    return cov / denominator


def compute_share_overturn_correlation(
    summaries: list[IssuerRemittanceSummary],
    codes: frozenset[str] = STRATEGIC_CARC_CODES,
) -> Decimal | None:
    """Correlate strategic CARC share with overturn rate across issuer summaries."""
    return compute_pearson_correlation(
        [summary.vague_share for summary in summaries],
        [summary.overturn_rate for summary in summaries],
    )


def compare_high_vs_low_vague_share(
    summaries: list[IssuerRemittanceSummary],
    *,
    share_threshold: Decimal | str = Decimal("0.25"),
) -> dict[str, object]:
    """Compare mean overturn rates between high and low vague-share issuers."""
    threshold = _to_decimal(share_threshold)
    high_group = [s for s in summaries if s.vague_share >= threshold]
    low_group = [s for s in summaries if s.vague_share < threshold]

    high_mean = (
        sum((s.overturn_rate for s in high_group), Decimal("0"))
        / Decimal(len(high_group))
        if high_group
        else None
    )
    low_mean = (
        sum((s.overturn_rate for s in low_group), Decimal("0"))
        / Decimal(len(low_group))
        if low_group
        else None
    )
    spread = (
        (high_mean - low_mean)
        if (high_mean is not None and low_mean is not None)
        else None
    )
    correlation = compute_pearson_correlation(
        [s.vague_share for s in summaries],
        [s.overturn_rate for s in summaries],
    )

    return {
        "threshold": threshold,
        "high_share_count": len(high_group),
        "low_share_count": len(low_group),
        "high_share_mean_overturn": high_mean,
        "low_share_mean_overturn": low_mean,
        "overturn_spread": spread,
        "pearson_r": correlation,
        "exceeds_benchmark_count": sum(
            1 for s in summaries if s.overturn_rate >= OVERTURN_BENCHMARK
        ),
    }


# ---------------------------------------------------------------------------
# Stratified overturn rates (Simpson's-paradox guard)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OverturnSlice:
    key: tuple[str, ...]
    appealed_count: int
    overturned_count: int

    @property
    def overturn_rate(self) -> Decimal:
        if self.appealed_count == 0:
            return Decimal("0")
        return Decimal(self.overturned_count) / Decimal(self.appealed_count)

    @property
    def status(self) -> str:
        return "zero_appeals" if self.appealed_count == 0 else "ok"


@dataclass(frozen=True)
class StratifiedOverturnResult:
    pooled: OverturnSlice
    slices: dict[tuple[str, ...], OverturnSlice]

    def to_dict(self) -> dict[str, object]:
        return {
            "pooled": {
                "appealed_count": self.pooled.appealed_count,
                "overturned_count": self.pooled.overturned_count,
                "overturn_rate": format(self.pooled.overturn_rate, "f"),
                "status": self.pooled.status,
            },
            "slices": {
                "/".join(key): {
                    "appealed_count": item.appealed_count,
                    "overturned_count": item.overturned_count,
                    "overturn_rate": format(item.overturn_rate, "f"),
                    "status": item.status,
                }
                for key, item in sorted(self.slices.items())
            },
        }


def _slice_counts(raw_appealed: object, raw_overturned: object) -> tuple[int, int]:
    for name, value in (
        ("appealed", raw_appealed),
        ("overturned", raw_overturned),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    appealed = int(raw_appealed)  # type: ignore[arg-type]
    overturned = int(raw_overturned)  # type: ignore[arg-type]
    if overturned > appealed:
        raise ValueError("overturned cannot exceed appealed")
    return appealed, overturned


def stratify_overturn_rates(
    records: list[dict[str, object]],
    *,
    group_by: tuple[str, ...] = ("issuer_id", "carc_code"),
) -> StratifiedOverturnResult:
    """Compute per-stratum and pooled overturn rates without flattening slices.

    Zero-appeal strata stay present with rate ``0`` and status ``zero_appeals``;
    they never dilute active strata or the pooled rate.
    """
    if not group_by:
        raise ValueError("group_by must name at least one field")

    grouped: dict[tuple[str, ...], list[int]] = {}
    pooled_appealed = 0
    pooled_overturned = 0

    for index, row in enumerate(records):
        key = tuple(str(row.get(field, "")).strip() for field in group_by)
        appealed, overturned = _slice_counts(
            row.get("appealed", 0), row.get("overturned", 0)
        )
        grouped.setdefault(key, [0, 0])
        grouped[key][0] += appealed
        grouped[key][1] += overturned
        pooled_appealed += appealed
        pooled_overturned += overturned

    slices = {
        key: OverturnSlice(key, counts[0], counts[1])
        for key, counts in grouped.items()
    }
    return StratifiedOverturnResult(
        pooled=OverturnSlice(("__pooled__",), pooled_appealed, pooled_overturned),
        slices=slices,
    )
