#!/usr/bin/env python3
"""Validate synthetic practice scenarios (no PHI, stdlib-only)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REQUIRED = {"scenario_id", "synthetic", "summary", "inputs", "expected_flags", "expected_actions", "citations"}


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"{path}: invalid JSON: {e}"]
    missing = REQUIRED - set(data.keys())
    if missing:
        errors.append(f"{path}: missing keys: {sorted(missing)}")
    if data.get("synthetic") is not True:
        errors.append(f"{path}: synthetic must be true")
    for key in ("expected_flags", "expected_actions", "citations"):
        val = data.get(key)
        if not isinstance(val, list) or not val or not all(isinstance(x, str) and x.strip() for x in val):
            errors.append(f"{path}: {key} must be a non-empty list of strings")
    if not isinstance(data.get("inputs"), dict) or not data["inputs"]:
        errors.append(f"{path}: inputs must be a non-empty object")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print("Usage: check_scenarios.py <scenario.json> [...] | <directory>")
        return 0 if len(argv) > 1 else 1
    paths: list[Path] = []
    for arg in argv[1:]:
        p = Path(arg)
        if p.is_dir():
            paths.extend(sorted(p.glob("*.json")))
        else:
            paths.append(p)
    if not paths:
        print("No scenario JSON files found.")
        return 1
    all_errors: list[str] = []
    seen_ids: dict[str, str] = {}
    for p in paths:
        errs = validate(p)
        if errs:
            all_errors.extend(errs)
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        sid = data["scenario_id"]
        if sid in seen_ids:
            all_errors.append(f"{p}: duplicate scenario_id {sid!r} (also {seen_ids[sid]})")
            continue
        seen_ids[sid] = p.name
        expected_name = f"{sid}.json"
        if p.name != expected_name:
            all_errors.append(f"{p}: filename should match scenario_id ({expected_name})")
            continue
        print(f"OK {p.name}: {sid} flags={len(data['expected_flags'])} actions={len(data['expected_actions'])}")
    if all_errors:
        for e in all_errors:
            print(f"ERROR {e}", file=sys.stderr)
        return 1
    print(f"SCENARIOS OK ({len(paths)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
