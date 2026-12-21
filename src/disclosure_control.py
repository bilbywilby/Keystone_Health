#!/usr/bin/env python3
"""Publication firewall for aggregate counts, suppression, and review gates.

Applies k-anonymity small-cell suppression (default k = 11) by omitting
counts rather than bucketing them, optional complementary suppression to
prevent differencing within a group, and a human-review gate whenever a
named provider or carrier appears.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DEFAULT_MIN_COHORT_SIZE = 11
DEFAULT_SUPPRESSION_TOKEN = "<SUPPRESSED>"


@dataclass(frozen=True)
class SuppressedCell:
    """Single aggregate row or cell after disclosure control."""

    dimensions: dict[str, Any]
    raw_count: int | None
    published_count: int | None
    suppressed: bool
    suppression_reason: str | None = None
    requires_human_review: bool = False


@dataclass(frozen=True)
class ReleaseDecision:
    """Overall release gate decision for a set of aggregate rows."""

    released_rows: list[SuppressedCell] = field(default_factory=list)
    suppressed_count: int = 0
    released_count: int = 0
    human_review_required: bool = False
    review_reasons: list[str] = field(default_factory=list)
    min_cohort_size: int = DEFAULT_MIN_COHORT_SIZE


def _has_named_entity(
    dimensions: dict[str, Any], entity_keys: tuple[str, ...]
) -> list[str]:
    named_fields: list[str] = []
    for key in entity_keys:
        val = dimensions.get(key)
        if isinstance(val, str) and val.strip():
            named_fields.append(key)
    return named_fields


def evaluate_aggregate_release(
    rows: list[dict[str, Any]],
    *,
    count_key: str = "count",
    min_cohort_size: int = DEFAULT_MIN_COHORT_SIZE,
    group_by_key: str | None = None,
    secondary_suppression: bool = True,
    entity_keys: tuple[str, ...] = (
        "provider",
        "provider_name",
        "carrier",
        "carrier_name",
        "facility",
    ),
    require_human_review_for_named_entities: bool = True,
) -> ReleaseDecision:
    """Apply k-anonymity small-cell suppression and named-entity review gates.

    Uses suppression (omitting raw counts when count < min_cohort_size) rather
    than bucketing.  When secondary_suppression is enabled and group_by_key is
    provided, a group with exactly one primary-suppressed row also suppresses
    its smallest un-suppressed row to prevent differencing.
    """
    if min_cohort_size < 1:
        raise ValueError("min_cohort_size must be at least 1")

    primary_suppressed: list[bool] = []
    review_flags: list[bool] = []
    review_reasons: list[str] = []

    for idx, row in enumerate(rows):
        if count_key not in row:
            raise KeyError(f"Missing required count key '{count_key}' in row {idx}")
        raw_val = row[count_key]
        if isinstance(raw_val, bool) or not isinstance(raw_val, int):
            raise TypeError(f"Count for '{count_key}' in row {idx} must be an int")
        if raw_val < 0:
            raise ValueError(f"Count for '{count_key}' in row {idx} cannot be negative")

        dims = {k: v for k, v in row.items() if k != count_key}
        named = _has_named_entity(dims, entity_keys)
        needs_review = bool(require_human_review_for_named_entities and named)
        if needs_review:
            for field_name in named:
                reason = f"Named entity field '{field_name}' present in row {idx}"
                if reason not in review_reasons:
                    review_reasons.append(reason)

        review_flags.append(needs_review)
        primary_suppressed.append(raw_val < min_cohort_size)

    suppressed_flags = list(primary_suppressed)
    suppression_reasons: list[str | None] = [
        (
            f"cohort size {rows[i][count_key]} < {min_cohort_size}"
            if primary_suppressed[i]
            else None
        )
        for i in range(len(rows))
    ]

    if secondary_suppression and group_by_key is not None:
        groups: dict[Any, list[int]] = {}
        for idx, row in enumerate(rows):
            groups.setdefault(row.get(group_by_key), []).append(idx)

        for grp, indices in groups.items():
            prim_indices = [i for i in indices if primary_suppressed[i]]
            if len(prim_indices) == 1:
                candidates = [i for i in indices if not suppressed_flags[i]]
                if candidates:
                    secondary_idx = min(candidates, key=lambda i: rows[i][count_key])
                    suppressed_flags[secondary_idx] = True
                    suppression_reasons[secondary_idx] = (
                        f"secondary suppression in group '{grp}' "
                        "to prevent differencing"
                    )

    released_rows: list[SuppressedCell] = []
    suppressed_total = 0
    released_total = 0

    for idx, row in enumerate(rows):
        dims = {k: v for k, v in row.items() if k != count_key}
        raw_val = row[count_key]
        is_suppressed = suppressed_flags[idx]
        if is_suppressed:
            suppressed_total += 1
            published_val: int | None = None
        else:
            released_total += 1
            published_val = raw_val

        released_rows.append(
            SuppressedCell(
                dimensions=dims,
                raw_count=raw_val,
                published_count=published_val,
                suppressed=is_suppressed,
                suppression_reason=suppression_reasons[idx],
                requires_human_review=review_flags[idx],
            )
        )

    return ReleaseDecision(
        released_rows=released_rows,
        suppressed_count=suppressed_total,
        released_count=released_total,
        human_review_required=any(review_flags),
        review_reasons=review_reasons,
        min_cohort_size=min_cohort_size,
    )


def format_rows_for_publication(
    decision: ReleaseDecision,
    *,
    suppression_token: str = DEFAULT_SUPPRESSION_TOKEN,
    block_unreviewed_named_entities: bool = True,
) -> list[dict[str, Any]]:
    """Serialize release rows for external output, redacting suppressed counts."""
    if block_unreviewed_named_entities and decision.human_review_required:
        raise PermissionError(
            "Release blocked: named entity rows require human review before publication."
        )

    formatted: list[dict[str, Any]] = []
    for cell in decision.released_rows:
        out = dict(cell.dimensions)
        out["count"] = suppression_token if cell.suppressed else cell.published_count
        out["suppressed"] = cell.suppressed
        formatted.append(out)
    return formatted
