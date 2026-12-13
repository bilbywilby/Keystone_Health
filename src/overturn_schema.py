#!/usr/bin/env python3
"""Overturn JSONL schema builder/validator with Simpson's-paradox detection.

Builds and validates ``stratified_slice`` / ``pooled_total`` records and the
companion summary payload, including sample-size and denominator warnings.
Standard library only (``json``, ``math``).  Technical tooling, not legal advice.
"""

from __future__ import annotations

import json
import math
from typing import Any, Sequence

SCHEMA_VERSION = "1.3"
VALID_RECORD_TYPES = ("stratified_slice", "pooled_total")
VALID_STATUSES = ("ok", "zero_appeals", "pending_only")
VALID_CORR_STATUSES = ("ok", "insufficient_sample", "zero_variance", "no_data")
DEFAULT_REVERSAL_DIMENSIONS: tuple[str, ...] = ("issuer_id", "carc_code")


class SchemaValidationError(ValueError):
    """Raised when an overturn JSONL record or summary payload violates schema rules."""


def _require_non_neg_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SchemaValidationError(
            f"{field_name} must be a non-negative integer, got {value!r}"
        )
    return value


def _optional_finite_float(value: Any, field_name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SchemaValidationError(
            f"{field_name} must be a float or None, got {value!r}"
        )
    num = float(value)
    if not math.isfinite(num):
        raise SchemaValidationError(
            f"{field_name} must be finite or None, got {value!r}"
        )
    return num


def _normalize_strata(
    strata: dict[str, str | None] | None,
    record_type: str,
) -> tuple[dict[str, str], str, list[dict[str, Any]]]:
    warnings: list[dict[str, Any]] = []
    if record_type == "pooled_total":
        return {}, "__POOLED__", warnings
    if not strata:
        raise SchemaValidationError(
            "stratified_slice requires a non-empty strata mapping"
        )

    normalized: dict[str, str] = {}
    for raw_key, raw_val in sorted(strata.items()):
        key = str(raw_key).strip()
        if not key:
            raise SchemaValidationError(
                "strata dimension keys must be non-empty strings"
            )
        if raw_val is None or str(raw_val).strip() == "":
            fallback = f"UNMAPPED_{key.upper()}"
            normalized[key] = fallback
            warnings.append(
                {
                    "code": "UNMAPPED_DIMENSION",
                    "severity": "warning",
                    "metric": key,
                    "observed": raw_val,
                    "threshold": None,
                    "message": f"Missing or blank {key} normalized to {fallback}.",
                }
            )
        else:
            normalized[key] = str(raw_val).strip()

    strata_key = "|".join(f"{k}={v}" for k, v in normalized.items())
    return normalized, strata_key, warnings


def build_overturn_record(
    *,
    record_type: str,
    total_appeals: int,
    resolved_appeals: int,
    overturned_appeals: int,
    upheld_appeals: int | None = None,
    strata: dict[str, str | None] | None = None,
    cohort_window: dict[str, str] | None = None,
    min_resolved_appeals_warning: int = 10,
) -> dict[str, Any]:
    """Build a validated stratified_slice or pooled_total record with warnings."""
    if record_type not in VALID_RECORD_TYPES:
        raise SchemaValidationError(f"Invalid record_type {record_type!r}")

    total_n = _require_non_neg_int(total_appeals, "total_appeals")
    resolved_n = _require_non_neg_int(resolved_appeals, "resolved_appeals")
    overturned_n = _require_non_neg_int(overturned_appeals, "overturned_appeals")

    if resolved_n > total_n:
        raise SchemaValidationError("resolved_appeals cannot exceed total_appeals")
    if overturned_n > resolved_n:
        raise SchemaValidationError(
            "overturned_appeals cannot exceed resolved_appeals"
        )

    if upheld_appeals is None:
        upheld_n = resolved_n - overturned_n
    else:
        upheld_n = _require_non_neg_int(upheld_appeals, "upheld_appeals")
        if overturned_n + upheld_n > resolved_n:
            raise SchemaValidationError(
                "overturned_appeals + upheld_appeals cannot exceed resolved_appeals"
            )

    pending_n = total_n - resolved_n
    norm_strata, strata_key, warnings = _normalize_strata(strata, record_type)

    if total_n == 0:
        status = "zero_appeals"
        rate_resolved = None
        rate_all = None
        pending_share = None
        warnings.append(
            {
                "code": "ZERO_APPEALS",
                "severity": "info",
                "metric": "total_appeals",
                "observed": 0,
                "threshold": 1,
                "message": "No appeals recorded in cohort; overturn rates set to None.",
            }
        )
    elif resolved_n == 0:
        status = "pending_only"
        rate_resolved = None
        rate_all = round(overturned_n / total_n, 6)
        pending_share = round(pending_n / total_n, 6)
        warnings.append(
            {
                "code": "PENDING_ONLY",
                "severity": "warning",
                "metric": "resolved_appeals",
                "observed": 0,
                "threshold": 1,
                "message": "All appeals remain pending; resolved overturn rate set to None.",
            }
        )
    else:
        status = "ok"
        rate_resolved = round(overturned_n / resolved_n, 6)
        rate_all = round(overturned_n / total_n, 6)
        pending_share = round(pending_n / total_n, 6)
        if resolved_n < min_resolved_appeals_warning:
            warnings.append(
                {
                    "code": "SMALL_SAMPLE_SIZE",
                    "severity": "warning",
                    "metric": "resolved_appeals",
                    "observed": resolved_n,
                    "threshold": min_resolved_appeals_warning,
                    "message": (
                        f"Resolved appeal count ({resolved_n}) is below minimum "
                        f"threshold ({min_resolved_appeals_warning}); rate "
                        "volatility is high."
                    ),
                }
            )

    record: dict[str, Any] = {
        "record_type": record_type,
        "schema_version": SCHEMA_VERSION,
        "strata": norm_strata,
        "strata_key": strata_key,
        "counts": {
            "total_appeals": total_n,
            "resolved_appeals": resolved_n,
            "pending_appeals": pending_n,
            "overturned_appeals": overturned_n,
            "upheld_appeals": upheld_n,
        },
        "rates": {
            "overturn_rate_resolved": rate_resolved,
            "overturn_rate_all_appeals": rate_all,
            "pending_share": pending_share,
        },
        "status": status,
        "warnings": warnings,
    }
    if cohort_window is not None:
        record["cohort_window"] = dict(cohort_window)
    return record


def validate_record(record: dict[str, Any]) -> None:
    """Validate structural invariants on a single JSONL overturn record."""
    if not isinstance(record, dict):
        raise SchemaValidationError("Record must be a dict")

    rec_type = record.get("record_type")
    if rec_type not in VALID_RECORD_TYPES:
        raise SchemaValidationError(f"Invalid record_type: {rec_type!r}")

    status = record.get("status")
    if status not in VALID_STATUSES:
        raise SchemaValidationError(f"Invalid status: {status!r}")

    strata = record.get("strata")
    strata_key = record.get("strata_key")
    if not isinstance(strata, dict) or not isinstance(strata_key, str) or not strata_key:
        raise SchemaValidationError(
            "Record must include strata dict and non-empty strata_key"
        )
    if rec_type == "pooled_total" and (strata != {} or strata_key != "__POOLED__"):
        raise SchemaValidationError(
            "pooled_total must have empty strata and strata_key '__POOLED__'"
        )

    counts = record.get("counts")
    if not isinstance(counts, dict):
        raise SchemaValidationError("Record must include counts dict")
    total_n = _require_non_neg_int(
        counts.get("total_appeals"), "counts.total_appeals"
    )
    resolved_n = _require_non_neg_int(
        counts.get("resolved_appeals"), "counts.resolved_appeals"
    )
    pending_n = _require_non_neg_int(
        counts.get("pending_appeals"), "counts.pending_appeals"
    )
    overturned_n = _require_non_neg_int(
        counts.get("overturned_appeals"), "counts.overturned_appeals"
    )
    upheld_n = _require_non_neg_int(
        counts.get("upheld_appeals"), "counts.upheld_appeals"
    )

    if resolved_n + pending_n != total_n:
        raise SchemaValidationError(
            "resolved_appeals + pending_appeals must equal total_appeals"
        )
    if overturned_n + upheld_n > resolved_n:
        raise SchemaValidationError(
            "overturned_appeals + upheld_appeals cannot exceed resolved_appeals"
        )

    rates = record.get("rates")
    if not isinstance(rates, dict):
        raise SchemaValidationError("Record must include rates dict")
    rate_resolved = _optional_finite_float(
        rates.get("overturn_rate_resolved"), "rates.overturn_rate_resolved"
    )
    rate_all = _optional_finite_float(
        rates.get("overturn_rate_all_appeals"), "rates.overturn_rate_all_appeals"
    )
    pending_share = _optional_finite_float(
        rates.get("pending_share"), "rates.pending_share"
    )

    if status == "zero_appeals":
        if total_n != 0 or any(
            v is not None for v in (rate_resolved, rate_all, pending_share)
        ):
            raise SchemaValidationError(
                "zero_appeals record must have 0 total_appeals and null rates"
            )
    elif status == "pending_only":
        if total_n == 0 or resolved_n != 0 or rate_resolved is not None:
            raise SchemaValidationError(
                "pending_only record must have total_n > 0, resolved_n == 0, "
                "and null resolved rate"
            )
    elif status == "ok":
        if resolved_n == 0 or rate_resolved is None:
            raise SchemaValidationError(
                "ok record requires resolved_appeals > 0 and non-null "
                "overturn_rate_resolved"
            )

    warnings = record.get("warnings")
    if not isinstance(warnings, list):
        raise SchemaValidationError("Record must include warnings list")
    for item in warnings:
        if not isinstance(item, dict) or not item.get("code") or not item.get("message"):
            raise SchemaValidationError(
                "Each warning must include non-empty code and message"
            )


def detect_stratum_reversals(
    slice_records: list[dict[str, Any]],
    compare_dimension: str = "issuer_id",
    min_resolved_appeals: int = 1,
) -> list[dict[str, Any]]:
    """Detect pairwise direction reversals between slice and pooled overturn rates.

    Compares entities along ``compare_dimension`` across shared context strata
    where every compared entity has at least ``min_resolved_appeals`` resolved
    appeals, then checks whether pooled rates reverse a consistent ordering.
    """
    min_res = _require_non_neg_int(min_resolved_appeals, "min_resolved_appeals")
    effective_min = max(1, min_res)
    active_records = [
        r
        for r in slice_records
        if r.get("status") == "ok"
        and int(r.get("counts", {}).get("resolved_appeals", 0)) >= effective_min
        and r.get("rates", {}).get("overturn_rate_resolved") is not None
        and compare_dimension in r.get("strata", {})
    ]
    if not active_records:
        return []

    entities = sorted({r["strata"][compare_dimension] for r in active_records})
    if len(entities) < 2:
        return []

    by_context: dict[tuple[tuple[str, str], ...], dict[str, dict[str, Any]]] = {}
    for rec in active_records:
        context_items = tuple(
            sorted(
                (k, v)
                for k, v in rec["strata"].items()
                if k != compare_dimension
            )
        )
        entity = rec["strata"][compare_dimension]
        by_context.setdefault(context_items, {})[entity] = rec

    reversals: list[dict[str, Any]] = []

    for i in range(len(entities)):
        for j in range(i + 1, len(entities)):
            ent_a, ent_b = entities[i], entities[j]
            shared_contexts: list[
                tuple[tuple[tuple[str, str], ...], dict[str, Any], dict[str, Any]]
            ] = []
            for ctx, ent_map in sorted(by_context.items()):
                if ent_a in ent_map and ent_b in ent_map:
                    shared_contexts.append((ctx, ent_map[ent_a], ent_map[ent_b]))

            if not shared_contexts:
                continue

            directions: list[str] = []
            per_stratum_rates: list[dict[str, Any]] = []
            pooled_ov_a = pooled_res_a = 0
            pooled_ov_b = pooled_res_b = 0

            for ctx, rec_a, rec_b in shared_contexts:
                rate_a = float(rec_a["rates"]["overturn_rate_resolved"])
                rate_b = float(rec_b["rates"]["overturn_rate_resolved"])
                if rate_a > rate_b:
                    directions.append("gt")
                elif rate_a < rate_b:
                    directions.append("lt")
                else:
                    directions.append("eq")

                pooled_ov_a += int(rec_a["counts"]["overturned_appeals"])
                pooled_res_a += int(rec_a["counts"]["resolved_appeals"])
                pooled_ov_b += int(rec_b["counts"]["overturned_appeals"])
                pooled_res_b += int(rec_b["counts"]["resolved_appeals"])

                per_stratum_rates.append(
                    {
                        "context": dict(ctx),
                        "resolved_appeals": {
                            ent_a: int(rec_a["counts"]["resolved_appeals"]),
                            ent_b: int(rec_b["counts"]["resolved_appeals"]),
                        },
                        "rates": {ent_a: rate_a, ent_b: rate_b},
                    }
                )

            if pooled_res_a == 0 or pooled_res_b == 0:
                continue

            pooled_rate_a = round(pooled_ov_a / pooled_res_a, 6)
            pooled_rate_b = round(pooled_ov_b / pooled_res_b, 6)

            if pooled_rate_a > pooled_rate_b:
                pooled_dir = "gt"
            elif pooled_rate_a < pooled_rate_b:
                pooled_dir = "lt"
            else:
                pooled_dir = "eq"

            unique_dirs = set(directions)
            if len(unique_dirs) == 1 and next(iter(unique_dirs)) in ("gt", "lt"):
                stratum_dir = next(iter(unique_dirs))
                if pooled_dir != stratum_dir:
                    reversals.append(
                        {
                            "compare_dimension": compare_dimension,
                            "min_resolved_appeals_applied": effective_min,
                            "entities": [ent_a, ent_b],
                            "stratum_direction": (
                                f"{ent_a} {'<' if stratum_dir == 'lt' else '>'} {ent_b}"
                            ),
                            "pooled_direction": (
                                f"{ent_a} "
                                f"{'<' if pooled_dir == 'lt' else ('>' if pooled_dir == 'gt' else '==')} "
                                f"{ent_b}"
                            ),
                            "pooled_rates": {
                                ent_a: pooled_rate_a,
                                ent_b: pooled_rate_b,
                            },
                            "strata_compared": per_stratum_rates,
                        }
                    )

    return reversals


def detect_reversals_across_dimensions(
    slice_records: list[dict[str, Any]],
    dimensions: Sequence[str] = DEFAULT_REVERSAL_DIMENSIONS,
    min_resolved_appeals: int = 1,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Evaluate reversals across multiple dimensions in one pass over slices."""
    min_res = _require_non_neg_int(min_resolved_appeals, "min_resolved_appeals")
    effective_min = max(1, min_res)

    ordered_dims: list[str] = []
    seen: set[str] = set()
    for dim in dimensions:
        if dim not in seen:
            seen.add(dim)
            ordered_dims.append(dim)

    if not ordered_dims:
        return [], []

    buckets: dict[str, list[dict[str, Any]]] = {dim: [] for dim in ordered_dims}
    for rec in slice_records:
        if rec.get("status") != "ok":
            continue
        if int(rec.get("counts", {}).get("resolved_appeals", 0)) < effective_min:
            continue
        if rec.get("rates", {}).get("overturn_rate_resolved") is None:
            continue
        strata = rec.get("strata", {})
        for dim in ordered_dims:
            if dim in strata:
                buckets[dim].append(rec)

    all_reversals: list[dict[str, Any]] = []
    for dim in ordered_dims:
        all_reversals.extend(
            detect_stratum_reversals(
                buckets[dim],
                compare_dimension=dim,
                min_resolved_appeals=effective_min,
            )
        )

    return ordered_dims, all_reversals


def build_summary_payload(
    *,
    generated_at: str,
    group_by: list[str],
    slice_records: list[dict[str, Any]],
    correlation: dict[str, Any],
    min_resolved_appeals_warning: int = 10,
    min_slices_for_correlation: int = 3,
    cohort_window: dict[str, str] | None = None,
    reversal_dimensions: Sequence[str] = DEFAULT_REVERSAL_DIMENSIONS,
    min_reversal_resolved_appeals: int | None = None,
) -> dict[str, Any]:
    """Build and validate the summary artifact, including multi-dimension reversal checks."""
    for rec in slice_records:
        validate_record(rec)
        if rec["record_type"] != "stratified_slice":
            raise SchemaValidationError(
                "slice_records must contain only stratified_slice entries"
            )

    total_appeals = sum(r["counts"]["total_appeals"] for r in slice_records)
    resolved_appeals = sum(r["counts"]["resolved_appeals"] for r in slice_records)
    overturned_appeals = sum(
        r["counts"]["overturned_appeals"] for r in slice_records
    )
    upheld_appeals = sum(r["counts"]["upheld_appeals"] for r in slice_records)

    pooled_total = build_overturn_record(
        record_type="pooled_total",
        total_appeals=total_appeals,
        resolved_appeals=resolved_appeals,
        overturned_appeals=overturned_appeals,
        upheld_appeals=upheld_appeals,
        cohort_window=cohort_window,
        min_resolved_appeals_warning=min_resolved_appeals_warning,
    )

    effective_reversal_min = (
        min_resolved_appeals_warning
        if min_reversal_resolved_appeals is None
        else min_reversal_resolved_appeals
    )
    dimensions_evaluated, reversals = detect_reversals_across_dimensions(
        slice_records,
        dimensions=reversal_dimensions,
        min_resolved_appeals=effective_reversal_min,
    )
    reversals_by_dimension: dict[str, int] = {dim: 0 for dim in dimensions_evaluated}
    for rev in reversals:
        dim = rev["compare_dimension"]
        reversals_by_dimension[dim] = reversals_by_dimension.get(dim, 0) + 1

    simpsons_paradox: dict[str, Any] = {
        "detected": len(reversals) > 0,
        "dimensions_evaluated": dimensions_evaluated,
        "min_resolved_appeals_threshold": max(
            1,
            _require_non_neg_int(
                effective_reversal_min, "min_reversal_resolved_appeals"
            ),
        ),
        "reversal_count": len(reversals),
        "reversals_by_dimension": reversals_by_dimension,
        "reversals": reversals,
        "warnings": [],
    }
    if reversals:
        simpsons_paradox["warnings"].append(
            {
                "code": "SIMPSONS_PARADOX_REVERSAL",
                "severity": "warning",
                "metric": "overturn_rate_resolved",
                "observed": len(reversals),
                "threshold": 0,
                "message": (
                    f"Detected {len(reversals)} direction reversal(s) across "
                    f"{', '.join(dimensions_evaluated)} between stratified slice "
                    "overturn rates and pooled totals."
                ),
            }
        )

    warning_counts: dict[str, int] = {}
    slices_with_warnings = 0
    for rec in slice_records:
        rec_warnings = rec["warnings"]
        if rec_warnings:
            slices_with_warnings += 1
        for warning in rec_warnings:
            code = warning["code"]
            warning_counts[code] = warning_counts.get(code, 0) + 1

    for warning in simpsons_paradox["warnings"]:
        code = warning["code"]
        warning_counts[code] = warning_counts.get(code, 0) + len(reversals)

    summary: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at,
        "group_by": list(group_by),
        "thresholds": {
            "min_resolved_appeals_warning": min_resolved_appeals_warning,
            "min_slices_for_correlation": min_slices_for_correlation,
            "min_reversal_resolved_appeals": simpsons_paradox[
                "min_resolved_appeals_threshold"
            ],
        },
        "pooled_total": pooled_total,
        "correlation": dict(correlation),
        "simpsons_paradox": simpsons_paradox,
        "slice_summary": {
            "total_slices": len(slice_records),
            "slices_with_resolved_appeals": sum(
                1 for r in slice_records if r["counts"]["resolved_appeals"] > 0
            ),
            "slices_pending_only": sum(
                1 for r in slice_records if r["status"] == "pending_only"
            ),
            "slices_zero_appeals": sum(
                1 for r in slice_records if r["status"] == "zero_appeals"
            ),
            "slices_with_warnings": slices_with_warnings,
            "warning_counts_by_code": dict(sorted(warning_counts.items())),
        },
    }
    validate_summary(summary)
    return summary


def validate_summary(summary: dict[str, Any]) -> None:
    """Validate structural invariants on the summary payload."""
    if not isinstance(summary, dict):
        raise SchemaValidationError("Summary must be a dict")
    if (
        not isinstance(summary.get("generated_at"), str)
        or not summary["generated_at"].strip()
    ):
        raise SchemaValidationError("Summary requires non-empty generated_at")
    if not isinstance(summary.get("group_by"), list) or not all(
        isinstance(x, str) for x in summary["group_by"]
    ):
        raise SchemaValidationError("Summary group_by must be a list of strings")

    pooled = summary.get("pooled_total")
    if not isinstance(pooled, dict):
        raise SchemaValidationError("Summary requires pooled_total dict")
    validate_record(pooled)
    if pooled["record_type"] != "pooled_total":
        raise SchemaValidationError(
            "pooled_total must have record_type 'pooled_total'"
        )

    corr = summary.get("correlation")
    if not isinstance(corr, dict):
        raise SchemaValidationError("Summary requires correlation dict")
    corr_status = corr.get("status")
    if corr_status not in VALID_CORR_STATUSES:
        raise SchemaValidationError(f"Invalid correlation status: {corr_status!r}")
    coeff = _optional_finite_float(
        corr.get("coefficient"), "correlation.coefficient"
    )
    if corr_status in ("insufficient_sample", "zero_variance", "no_data") and coeff is not None:
        raise SchemaValidationError(
            f"correlation.coefficient must be None when status is {corr_status!r}"
        )

    sp = summary.get("simpsons_paradox")
    if not isinstance(sp, dict):
        raise SchemaValidationError("Summary requires simpsons_paradox dict")
    if not isinstance(sp.get("detected"), bool):
        raise SchemaValidationError("simpsons_paradox.detected must be a bool")
    rev_count = _require_non_neg_int(
        sp.get("reversal_count"), "simpsons_paradox.reversal_count"
    )
    reversals = sp.get("reversals")
    if not isinstance(reversals, list) or len(reversals) != rev_count:
        raise SchemaValidationError(
            "simpsons_paradox.reversals must be a list matching reversal_count"
        )
    if sp["detected"] != (rev_count > 0):
        raise SchemaValidationError(
            "simpsons_paradox.detected must match reversal_count > 0"
        )
    dims_evaluated = sp.get("dimensions_evaluated")
    if not isinstance(dims_evaluated, list) or not all(
        isinstance(dim, str) for dim in dims_evaluated
    ):
        raise SchemaValidationError(
            "simpsons_paradox.dimensions_evaluated must be a list of strings"
        )
    for rev in reversals:
        if not isinstance(rev, dict) or not isinstance(
            rev.get("compare_dimension"), str
        ):
            raise SchemaValidationError(
                "Each reversal entry must include string compare_dimension"
            )
    rev_by_dim = sp.get("reversals_by_dimension")
    if not isinstance(rev_by_dim, dict):
        raise SchemaValidationError(
            "simpsons_paradox.reversals_by_dimension must be a dict"
        )
    for key, value in rev_by_dim.items():
        if not isinstance(key, str):
            raise SchemaValidationError(
                "reversals_by_dimension keys must be strings"
            )
        _require_non_neg_int(
            value, f"simpsons_paradox.reversals_by_dimension.{key}"
        )

    slice_summary = summary.get("slice_summary")
    if not isinstance(slice_summary, dict):
        raise SchemaValidationError("Summary requires slice_summary dict")
    for field in (
        "total_slices",
        "slices_with_resolved_appeals",
        "slices_pending_only",
        "slices_zero_appeals",
        "slices_with_warnings",
    ):
        _require_non_neg_int(slice_summary.get(field), f"slice_summary.{field}")
    if not isinstance(slice_summary.get("warning_counts_by_code"), dict):
        raise SchemaValidationError(
            "slice_summary.warning_counts_by_code must be a dict"
        )


def serialize_jsonl(records: list[dict[str, Any]]) -> str:
    """Validate and serialize records into newline-delimited JSON."""
    lines: list[str] = []
    for rec in records:
        validate_record(rec)
        lines.append(json.dumps(rec, separators=(",", ":"), allow_nan=False))
    return "\n".join(lines) + ("\n" if lines else "")
