#!/usr/bin/env python3
"""Example integration of disclosure_control into a JSON mart exporter.

Applies small-cell suppression, complementary suppression, and the
named-entity review gate immediately before rows are written to disk.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from src.disclosure_control import (
    DEFAULT_MIN_COHORT_SIZE,
    DEFAULT_SUPPRESSION_TOKEN,
    evaluate_aggregate_release,
    format_rows_for_publication,
)


def _atomic_write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(target.parent, 0o700)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_mart_", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, target)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def export_protected_mart(
    aggregate_rows: list[dict[str, Any]],
    output_path: str | Path,
    *,
    count_key: str = "count",
    min_cohort_size: int = DEFAULT_MIN_COHORT_SIZE,
    group_by_key: str | None = "rating_area",
    secondary_suppression: bool = True,
    human_review_approved: bool = False,
    suppression_token: str = DEFAULT_SUPPRESSION_TOKEN,
) -> dict[str, Any]:
    """Evaluate disclosure rules and write a protected mart JSON artifact.

    If named entities are present and human_review_approved is False,
    publication is blocked before any rows are written to output_path.
    """
    decision = evaluate_aggregate_release(
        aggregate_rows,
        count_key=count_key,
        min_cohort_size=min_cohort_size,
        group_by_key=group_by_key,
        secondary_suppression=secondary_suppression,
        require_human_review_for_named_entities=True,
    )

    published_rows = format_rows_for_publication(
        decision,
        suppression_token=suppression_token,
        block_unreviewed_named_entities=not human_review_approved,
    )

    payload = {
        "disclosure_policy": {
            "method": "suppression_only",
            "min_cohort_size": decision.min_cohort_size,
            "suppression_token": suppression_token,
            "secondary_suppression": secondary_suppression,
            "group_by_key": group_by_key,
            "suppressed_count": decision.suppressed_count,
            "released_count": decision.released_count,
            "human_review_required": decision.human_review_required,
            "human_review_approved": human_review_approved,
            "review_reasons": decision.review_reasons,
        },
        "rows": published_rows,
        "cell_audit": [
            {
                "dimensions": cell.dimensions,
                "published_count": cell.published_count,
                "suppressed": cell.suppressed,
                "suppression_reason": cell.suppression_reason,
                "requires_human_review": cell.requires_human_review,
            }
            for cell in decision.released_rows
        ],
    }

    target = Path(output_path)
    _atomic_write_text(target, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return asdict_summary(payload)


def asdict_summary(payload: dict[str, Any]) -> dict[str, Any]:
    policy = payload["disclosure_policy"]
    return {
        "released_count": policy["released_count"],
        "suppressed_count": policy["suppressed_count"],
        "human_review_required": policy["human_review_required"],
    }
