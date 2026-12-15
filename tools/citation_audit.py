#!/usr/bin/env python3
"""Citation/verification audit for governed JSON rule files (stdlib only).

Reports rules where verified is false and prints citations for human review.
Exit 0 in report mode; exit 1 with --strict if any unverified rules remain.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

DEFAULT = Path("references/deadline_rules.json")


def audit_file(path: Path) -> tuple[int, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rules_obj = data.get("rules", {})
    if isinstance(rules_obj, dict):
        items = list(rules_obj.items())  # (name, rule)
    else:
        items = [(r.get("name") or r.get("id") or "?", r) for r in rules_obj if isinstance(r, dict)]
    total = 0
    unverified = 0
    for name, rule in items:
        if not isinstance(rule, dict):
            continue
        citation = rule.get("citation")
        if citation is None and "id" not in rule and "name" not in rule and not name:
            continue
        total += 1
        if not rule.get("verified", False):
            unverified += 1
            label = rule.get("name") or rule.get("id") or name or "?"
            print(f"UNVERIFIED  {path}: {label}  citation={citation}")
    return total, unverified


def main(argv: list[str]) -> int:
    strict = "--strict" in argv
    paths = [Path(a) for a in argv if not a.startswith("--")] or [DEFAULT]
    tot = unv = 0
    for p in paths:
        t, u = audit_file(p)
        tot += t
        unv += u
    print(f"{tot} rules audited, {unv} unverified")
    return 1 if strict and unv else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
