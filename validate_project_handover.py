#!/usr/bin/env python3
"""Validate project_HANDOVER.json against required contract sections and repo paths."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

REQUIRED_TOP_KEYS = [
    "handover_version",
    "target_module",
    "entrypoint_contracts",
    "security_controls",
    "routing_rules",
]
ALLOWED_ENTRY_KINDS = {"function", "cli", "method", "endpoint"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _is_non_empty_str(val: Any) -> bool:
    return isinstance(val, str) and bool(val.strip())


def validate_handover_data(data: Any, repo_root: Path) -> List[str]:
    errors: List[str] = []
    if not isinstance(data, dict):
        return ["Root payload must be a JSON object."]

    for key in REQUIRED_TOP_KEYS:
        if key not in data:
            errors.append(f"Missing required top-level key: '{key}'.")

    extra_top = sorted(set(data.keys()) - set(REQUIRED_TOP_KEYS))
    if extra_top:
        errors.append(f"Unexpected top-level keys: {', '.join(extra_top)}.")

    # 1. handover_version
    hv = data.get("handover_version")
    if isinstance(hv, dict):
        for field in ("version", "schema_revision"):
            if not _is_non_empty_str(hv.get(field)):
                errors.append(f"handover_version.{field} must be a non-empty string.")
        updated_at = hv.get("updated_at")
        if not isinstance(updated_at, str) or not DATE_RE.match(updated_at):
            errors.append("handover_version.updated_at must match YYYY-MM-DD.")
    elif "handover_version" in data:
        errors.append("handover_version must be an object.")

    # 2. target_module
    tm = data.get("target_module")
    if isinstance(tm, dict):
        for field in ("name", "path", "scope"):
            if not _is_non_empty_str(tm.get(field)):
                errors.append(f"target_module.{field} must be a non-empty string.")
        mod_path = tm.get("path")
        if _is_non_empty_str(mod_path) and not (repo_root / mod_path).exists():
            errors.append(f"target_module.path does not exist on disk: '{mod_path}'.")
        for sec in tm.get("secondary_modules", []):
            if not _is_non_empty_str(sec):
                errors.append("target_module.secondary_modules entries must be non-empty strings.")
            elif not (repo_root / sec).exists():
                errors.append(f"Secondary module path missing on disk: '{sec}'.")
    elif "target_module" in data:
        errors.append("target_module must be an object.")

    # 3. entrypoint_contracts
    eps = data.get("entrypoint_contracts")
    if isinstance(eps, list) and eps:
        seen_names = set()
        for idx, ep in enumerate(eps):
            prefix = f"entrypoint_contracts[{idx}]"
            if not isinstance(ep, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            name = ep.get("name")
            if not _is_non_empty_str(name):
                errors.append(f"{prefix}.name must be a non-empty string.")
            elif name in seen_names:
                errors.append(f"Duplicate entrypoint contract name: '{name}'.")
            else:
                seen_names.add(name)
            if ep.get("kind") not in ALLOWED_ENTRY_KINDS:
                errors.append(
                    f"{prefix}.kind must be one of {sorted(ALLOWED_ENTRY_KINDS)}."
                )
            if not isinstance(ep.get("inputs"), list):
                errors.append(f"{prefix}.inputs must be a list.")
            outputs = ep.get("outputs")
            if not isinstance(outputs, dict) or not _is_non_empty_str(outputs.get("type")):
                errors.append(f"{prefix}.outputs.type must be a non-empty string.")
            if not _is_non_empty_str(ep.get("error_behavior")):
                errors.append(f"{prefix}.error_behavior must be a non-empty string.")
    elif "entrypoint_contracts" in data:
        errors.append("entrypoint_contracts must be a non-empty list.")

    # 4. security_controls
    sc = data.get("security_controls")
    if isinstance(sc, dict):
        for group in ("invariants", "input_validation", "data_handling", "integrity_checks"):
            items = sc.get(group)
            if not isinstance(items, list) or not items or not all(_is_non_empty_str(x) for x in items):
                errors.append(f"security_controls.{group} must be a non-empty list of strings.")
    elif "security_controls" in data:
        errors.append("security_controls must be an object.")

    # 5. routing_rules
    rr = data.get("routing_rules")
    if isinstance(rr, list) and rr:
        seen_ids = set()
        seen_priorities = set()
        for idx, rule in enumerate(rr):
            prefix = f"routing_rules[{idx}]"
            if not isinstance(rule, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            rid = rule.get("id")
            if not _is_non_empty_str(rid):
                errors.append(f"{prefix}.id must be a non-empty string.")
            elif rid in seen_ids:
                errors.append(f"Duplicate routing rule id: '{rid}'.")
            else:
                seen_ids.add(rid)
            prio = rule.get("priority")
            if isinstance(prio, bool) or not isinstance(prio, int) or prio < 1:
                errors.append(f"{prefix}.priority must be a positive integer.")
            elif prio in seen_priorities:
                errors.append(f"Duplicate routing rule priority: {prio}.")
            else:
                seen_priorities.add(prio)
            for req_str in ("condition", "target", "fallback"):
                if not _is_non_empty_str(rule.get(req_str)):
                    errors.append(f"{prefix}.{req_str} must be a non-empty string.")
    elif "routing_rules" in data:
        errors.append("routing_rules must be a non-empty list.")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate project_HANDOVER.json")
    parser.add_argument(
        "--file",
        type=Path,
        default=Path("project_HANDOVER.json"),
        help="Path to project_HANDOVER.json",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root for path existence checks",
    )
    args = parser.parse_args()

    if not args.file.is_file():
        print(f"FAIL: File not found: {args.file}", file=sys.stderr)
        return 1

    try:
        payload = json.loads(args.file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL: Invalid JSON in {args.file}: {exc}", file=sys.stderr)
        return 1

    errors = validate_handover_data(payload, args.repo_root.resolve())
    if errors:
        print(f"FAIL: {len(errors)} validation error(s) in {args.file}:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"OK: {args.file} passed contract validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
