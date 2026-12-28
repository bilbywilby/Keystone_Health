"""Effective‑date / sunset checker for rule packs (stdlib‑only)."""

from __future__ import annotations

import json
from datetime import datetime, date
from pathlib import Path
from typing import Any, Dict, List


def load_rule_pack(path: str) -> dict[str, Any]:
    """Load a JSON rule pack that may contain effective_date / sunset fields."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(p)
    return json.loads(p.read_text(encoding="utf-8"))


def is_effective(pack: dict[str, Any], check_date: date | None = None) -> bool:
    """Return True if the rule pack is active on *check_date* (default: today)."""
    if check_date is None:
        check_date = date.today()
    eff_str = pack.get("effective_date")
    sun_str = pack.get("sunset_date")
    if not eff_str:
        return True  # no start bound = always effective
    try:
        eff = datetime.strptime(eff_str, "%Y-%m-%d").date()
    except ValueError:
        return False
    if check_date < eff:
        return False
    if sun_str:
        try:
            sun = datetime.strptime(sun_str, "%Y-%m-%d").date()
            if check_date > sun:
                return False
        except ValueError:
            pass
    return True


def check_pack_health(pack_dir: str) -> Dict[str, Any]:
    """Inspect every JSON file in *pack_dir* and report which are effective/expired
    and whether they have missing effective/sunset dates."""
    p = Path(pack_dir)
    report: Dict[str, Any] = {"total": 0, "effective": 0, "expired": 0, "missing_effective": 0, "details": []}
    for file in sorted(p.glob("*.json")):
        report["total"] += 1
        try:
            pack = load_rule_pack(str(file))
        except Exception as exc:
            report["details"].append({"file": file.name, "error": str(exc)})
            report["expired"] += 1
            continue
        effective = is_effective(pack)
        if effective:
            report["effective"] += 1
        else:
            report["expired"] += 1
        if not pack.get("effective_date"):
            report["missing_effective"] += 1
        report["details"].append(
            {
                "file": file.name,
                "effective": effective,
                "has_effective": bool(pack.get("effective_date")),
                "has_sunset": bool(pack.get("sunset_date")),
            }
        )
    return report