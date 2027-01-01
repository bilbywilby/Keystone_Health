"""Type-safe form routing for Keystone dispute packets."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Mapping, Optional

DEFAULT_CATALOG: Dict[str, Dict[str, str]] = {
    "SOL-EXPIRED": {
        "form_id": "KH-07",
        "action": "Send time-barred debt dispute & cease-collection notice",
    },
    "FDCPA-VALIDATION": {
        "form_id": "KH-02",
        "action": "Request 30-day itemized debt validation",
    },
    "NSA-BALANCE-BILL": {
        "form_id": "KH-07",
        "action": "File No Surprises Act / PA Act 252 billing dispute",
    },
    "ECA-501R-PENDING": {
        "form_id": "KH-09",
        "action": "Submit hospital financial assistance (FAP) application",
    },
    "KH-IDX": {"form_id": "KH-IDX", "action": "Review master dispute checklist"},
}


def _load_catalog() -> Dict[str, Dict[str, str]]:
    """Load the form catalog, merging defaults with any environment override.

    The ``KEYSTONE_AUDIT_FORM_CATALOG`` environment variable, if set, should
    contain a JSON-encoded dict mapping rule codes to form-metadata dicts.
    It is shallow-merged on top of the built-in defaults, so any key present
    in the env-var overrides the default, and any default not overridden is
    retained.  Malformed JSON is silently ignored so the gateway never crashes
    on a bad env-var value.
    """
    catalog = {k: dict(v) for k, v in DEFAULT_CATALOG.items()}
    raw_override = os.environ.get("KEYSTONE_AUDIT_FORM_CATALOG", "").strip()
    if not raw_override:
        return catalog
    try:
        parsed = json.loads(raw_override)
    except json.JSONDecodeError:
        return catalog
    if not isinstance(parsed, Mapping):
        return catalog
    for key, value in parsed.items():
        if isinstance(key, str) and isinstance(value, Mapping):
            action = value.get("action")
            if isinstance(action, str) and action.strip():
                catalog[key.strip().upper()] = {
                    "form_id": key.strip().upper(),
                    "action": action.strip(),
                }
    return catalog


_CATALOG = _load_catalog()


def route_finding(rule_code: str, days_remaining: int | None = None) -> dict[str, object]:
    """Return the form ID, urgency, and action for a given rule code.

    Urgency logic:
      - ``OVERDUE``   if days_remaining is not None and days_remaining < 0
      - ``URGENT``    if days_remaining is not None and 0 <= days_remaining <= 7
      - ``STANDARD``  otherwise (including ``days_remaining`` is None)

    The form metadata (``form_id``, ``action``) is taken from the merged
    catalog (built-in defaults + any ``KEYSTONE_AUDIT_FORM_CATALOG`` override).

    Parameters
    ----------
    rule_code:
        The statutory rule code string (e.g. ``"SOL-EXPIRED"``).
    days_remaining:
        Days remaining until the deadline expires.  Used solely for urgency
        classification; may be ``None`` when the exact offset is unknown.

    Returns
    -------
    dict with keys:

    - ``rule_code``: the input rule code string.
    - ``days_remaining``: the input offset (or ``None``).
    - ``urgency``: one of ``"OVERDUE"``, ``"URGENT"``, or ``"STANDARD"``.
    - ``form_id``: the form identifier from the catalog (default ``"KH-IDX"``
      if the code is not found).
    - ``action``: the human-readable action description from the catalog
      (default "Review master dispute checklist" if the code is not found).
    - ``valid``: ``True`` when *form_id* is one of the known KH-* codes,
      ``False`` otherwise (useful for UI warning banners).
    """
    entry = _CATALOG.get(
        rule_code, {"form_id": "KH-IDX", "action": "Review master dispute checklist"}
    )
    urgency = (
        "OVERDUE"
        if days_remaining is not None and days_remaining < 0
        else ("URGENT" if days_remaining is not None and days_remaining <= 7 else "STANDARD")
    )
    form_id = entry.get("form_id", "KH-IDX")
    action = entry.get("action", "Review master dispute checklist")

    return {
        "rule_code": rule_code,
        "days_remaining": days_remaining,
        "urgency": urgency,
        "form_id": form_id,
        "action": action,
        "valid": form_id not in ("KH-IDX", ""),
    }