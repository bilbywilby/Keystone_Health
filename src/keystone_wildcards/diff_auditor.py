"""Golden rule-version diff auditor (#9).

Runs the entire ``fixtures/`` corpus across two rule configurations (or two Git
commits) and emits a compact diff showing only findings whose status, dollar
exposure, or deadline shifted. This prevents silent statutory logic regressions
when updating PA rating areas, MPFS/GPCI multipliers, or holiday tables for a
new plan year.

Comparison
----------

By default the auditor compares the ``status``, ``deadline``, and ``exposure``
fields of each fixture dict.  Custom field lists can be supplied via the
``fields`` parameter, and a custom ``compare`` callable can be used for
non‑equality checks (e.g. range‑overlap, percentage-change thresholds).

The function returns a list of per‑fixture diff entries.  A convenience
helper, :func:`get_diff_summary`, can compute summary statistics from the
returned list.
"""

from __future__ import annotations

from typing import Any, Callable, Sequence


def _diff_values(old: Any, new: Any, compare: Callable[[Any, Any], bool]) -> bool:
    """Return True if *old* and *new* are considered different per *compare*."""
    try:
        return compare(old, new)
    except Exception:
        return old != new


def diff_findings(
    baseline: dict[str, dict[str, Any]],
    candidate: dict[str, dict[str, Any]],
    fields: Sequence[str] | None = None,
    *,
    compare: Callable[[Any, Any], bool] | None = None,
) -> list[dict[str, Any]]:
    """Compare two rule‑configuration maps and return only the changed findings.

    Parameters
    ----------
    baseline:
        Mapping of ``fixture_id`` → record dict (e.g. ``{"C1": {"status": "active", ...}}``).
    candidate:
        Mapping of the same structure, representing the new rule set.
    fields:
        Sequence of dict key names to compare.  If ``None``, the default
        comparison fields are ``["status", "deadline", "exposure"]``.
    compare:
        Optional binary callable ``(old_value, new_value) -> bool`` that
        returns ``True`` if the values are considered *different*.  If ``None``
        the default is ``lambda o, n: o != n`` (strict inequality).

    Returns
    -------
    list[dict]
        Each dict contains the fixture‑level diff for one fixture whose at
        least one requested field differed.  Entries have the following keys:

        - ``fixture_id``: the key shared by both dicts
        - ``before_status``: status under the baseline rule set (or ``None``)
        - ``after_status``: status under the candidate rule set (or ``None``)
        - ``before_deadline``: deadline string under baseline (or ``None``)
        - ``after_deadline``: deadline string under candidate (or ``None``)

    Example
    -------
    >>> baseline = {
    ...     "C1": {"status": "active", "deadline": "2027-01-01", "exposure": 100},
    ...     "C2": {"status": "pending", "deadline": "2026-06-01", "exposure": 50},
    ... }
    >>> candidate = {
    ...     "C1": {"status": "expired", "deadline": "2026-12-31", "exposure": 100},
    ...     "C2": {"status": "pending", "deadline": "2026-06-01", "exposure": 75},
    ... }
    >>> result = diff_auditor.diff_findings(baseline, candidate)
    >>> result  # noqa: E501
    [{'fixture_id': 'C1', 'before_status': 'active', 'after_status': 'expired',
      'before_deadline': '2027-01-01', 'after_deadline': '2026-12-31'}]
    >>> diff_auditor.get_diff_summary(result)  # doctest: +SKIP
    {'total': 2, 'changed': 1, 'field_changes': {'status': 1, 'deadline': 1}}
    """
    if compare is None:

        def compare(old: Any, new: Any) -> bool:
            return old != new

    if fields is None:
        fields = ["status", "deadline", "exposure"]

    all_keys = sorted(set(baseline) | set(candidate))
    changed: list[dict[str, Any]] = []
    field_counts: dict[str, int] = {f: 0 for f in fields}

    for key in all_keys:
        before = baseline.get(key)
        after = candidate.get(key)

        if not isinstance(before, dict) or not isinstance(after, dict):
            if before != after:
                changed.append(
                    {
                        "fixture_id": key,
                        "before_status": before.get("status") if isinstance(before, dict) else None,
                        "after_status": after.get("status") if isinstance(after, dict) else None,
                        "before_deadline": before.get("deadline") if isinstance(before, dict) else None,
                        "after_deadline": after.get("deadline") if isinstance(after, dict) else None,
                    }
                )
                for f in fields:
                    if f in before or f in after:
                        field_counts[f] = field_counts.get(f, 0) + 1
            continue

        field_diff_count = 0
        entry: dict[str, Any] = {"fixture_id": key}

        for field in fields:
            old_val = before.get(field)
            new_val = after.get(field)
            if _diff_values(old_val, new_val, compare):
                field_diff_count += 1
                entry[f"before_{field}"] = old_val
                entry[f"after_{field}"] = new_val

        if field_diff_count > 0:
            entry["fixture_id"] = key
            entry["before_status"] = before.get("status")
            entry["after_status"] = after.get("status")
            entry["before_deadline"] = before.get("deadline")
            entry["after_deadline"] = after.get("deadline")
            changed.append(entry)

            for f in fields:
                if f in before or f in after:
                    if _diff_values(before.get(f), after.get(f), compare):
                        field_counts[f] = field_counts.get(f, 0) + 1

    return changed


def get_diff_summary(changed: list[dict[str, Any]]) -> dict[str, int]:
    """Compute summary statistics from a ``diff_findings`` result list.

    Returns a dict with keys::

    - ``"total"``: number of fixtures compared (derived from the range of
      fixture IDs, or len(changed) if fixture IDs are not sequential).
    - ``"changed"``: number of fixtures with at least one field difference.
    - ``"field_changes"``: ``{field_name: count_of_changes}``.
    """
    total = max(
        (int(d.get("fixture_id", "").split("_")[-1]) if "_" in d.get("fixture_id", "") else 0
         for d in changed),
        default=0,
    ) + 1 if changed else 0
    field_counts: dict[str, int] = {}
    for entry in changed:
        for f, v in entry.items():
            if isinstance(v, int) and f != "fixture_id":
                field_counts[f] = field_counts.get(f, 0) + 1
    return {
        "total": total,
        "changed": len(changed),
        "field_changes": field_counts,
    }