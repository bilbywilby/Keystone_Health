"""Deterministic drift/shape checks for PA rating-area reference snapshots.

Stdlib-only. Designed for unittest/pytest discovery and offline Termux runs.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping

CANONICAL_RATING_AREAS: tuple[str, ...] = tuple(f"RA{i}" for i in range(1, 10))
CANONICAL_RA_SET: frozenset[str] = frozenset(CANONICAL_RATING_AREAS)


@dataclass(frozen=True)
class AreaDriftReport:
    rating_area: str
    added_keys: tuple[str, ...]
    removed_keys: tuple[str, ...]
    changed_values: tuple[tuple[str, str, str], ...]

    @property
    def has_drift(self) -> bool:
        return bool(self.added_keys or self.removed_keys or self.changed_values)


@dataclass(frozen=True)
class FilingYearDriftReport:
    base_year: int
    target_year: int
    missing_areas: tuple[str, ...]
    extra_areas: tuple[str, ...]
    per_area: dict[str, AreaDriftReport]

    @property
    def any_drift(self) -> bool:
        return bool(
            self.missing_areas
            or self.extra_areas
            or any(report.has_drift for report in self.per_area.values())
        )


def _normalize_scalar(value: Any) -> str:
    """Normalize a scalar for drift comparison.

    Decimal-like values (int/Decimal/numeric strings) are canonicalized so
    equivalent representations compare equal. Non-numeric strings are kept as
    stripped strings. Bools/None are repr'd.
    """
    if isinstance(value, bool) or value is None:
        return repr(value)
    if isinstance(value, (int, Decimal)):
        dec = Decimal(str(value))
        if not dec.is_finite():
            raise ValueError(f"Non-finite numeric value in reference JSON: {value!r}")
        return format(dec.normalize(), "f")
    if isinstance(value, str):
        s = value.strip()
        # Try decimal normalization for numeric strings; fall back to raw string.
        try:
            dec = Decimal(s)
        except (InvalidOperation, ValueError):
            return s
        if not dec.is_finite():
            raise ValueError(f"Non-finite numeric value in reference JSON: {value!r}")
        return format(dec.normalize(), "f")
    return repr(value)


def _flatten_area_entries(area_obj: Any, prefix: str = "") -> dict[str, str]:
    if not isinstance(area_obj, Mapping):
        raise TypeError(f"Expected mapping for rating area payload at {prefix or '<root>'}")
    flattened: dict[str, str] = {}
    for raw_key, raw_val in area_obj.items():
        if not isinstance(raw_key, str) or raw_key != raw_key.strip():
            raise ValueError(f"Non-canonical key in reference JSON: {raw_key!r}")
        path = f"{prefix}.{raw_key}" if prefix else raw_key
        if isinstance(raw_val, Mapping):
            flattened.update(_flatten_area_entries(raw_val, path))
        elif isinstance(raw_val, (list, tuple)):
            normalized_items = sorted(_normalize_scalar(item) for item in raw_val)
            flattened[path] = "|".join(normalized_items)
        else:
            flattened[path] = _normalize_scalar(raw_val)
    return flattened


def validate_rating_area_keys(year_payload: Mapping[str, Any], *, year: int) -> None:
    if not isinstance(year_payload, Mapping):
        raise TypeError(f"Reference payload for year {year} must be a mapping")
    keys = set(year_payload.keys())
    missing = sorted(CANONICAL_RA_SET - keys)
    extra = sorted(keys - CANONICAL_RA_SET)
    if missing or extra:
        raise ValueError(
            f"Year {year} rating-area key mismatch: missing={missing}, extra={extra}"
        )
    for key in CANONICAL_RATING_AREAS:
        if not isinstance(year_payload[key], Mapping):
            raise TypeError(f"Year {year} rating area {key} must be a mapping")


def diff_service_area_snapshots(
    snapshot_2026: Mapping[str, Any],
    snapshot_2027: Mapping[str, Any],
    *,
    base_year: int = 2026,
    target_year: int = 2027,
) -> FilingYearDriftReport:
    validate_rating_area_keys(snapshot_2026, year=base_year)
    validate_rating_area_keys(snapshot_2027, year=target_year)

    keys_2026 = set(snapshot_2026.keys())
    keys_2027 = set(snapshot_2027.keys())
    missing_areas = tuple(sorted(keys_2026 - keys_2027))
    extra_areas = tuple(sorted(keys_2027 - keys_2026))

    per_area: dict[str, AreaDriftReport] = {}
    for ra in CANONICAL_RATING_AREAS:
        flat_2026 = _flatten_area_entries(snapshot_2026[ra])
        flat_2027 = _flatten_area_entries(snapshot_2027[ra])

        added = tuple(sorted(set(flat_2027) - set(flat_2026)))
        removed = tuple(sorted(set(flat_2026) - set(flat_2027)))
        changed: list[tuple[str, str, str]] = []
        for key in sorted(set(flat_2026) & set(flat_2027)):
            if flat_2026[key] != flat_2027[key]:
                changed.append((key, flat_2026[key], flat_2027[key]))

        per_area[ra] = AreaDriftReport(
            rating_area=ra,
            added_keys=added,
            removed_keys=removed,
            changed_values=tuple(changed),
        )

    return FilingYearDriftReport(
        base_year=base_year,
        target_year=target_year,
        missing_areas=missing_areas,
        extra_areas=extra_areas,
        per_area=per_area,
    )


def detect_service_area_drift(
    year_2026: dict[str, Any],
    year_2027: dict[str, Any],
) -> dict[str, dict[str, list[str]]]:
    """Simple per-area drift summary (added/removed flattened keys + changed values).

    Convenience wrapper over diff_service_area_snapshots for callers that want a
    plain dict report.
    """
    report = diff_service_area_snapshots(year_2026, year_2027)
    drift: dict[str, dict[str, list[str]]] = {}
    for area in CANONICAL_RATING_AREAS:
        ar = report.per_area[area]
        if ar.has_drift:
            changed = [f"{k}:{old}->{new}" for k, old, new in ar.changed_values]
            drift[area] = {
                "added": list(ar.added_keys),
                "removed": list(ar.removed_keys),
                "changed": changed,
            }
    return drift
