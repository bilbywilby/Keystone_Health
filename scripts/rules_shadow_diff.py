#!/usr/bin/env python3
"""Shadow diff: compare two rule JSON files and report structural deltas (stdlib-only).

Fail-closed: parse/shape errors return exit 1. Drift with --fail-on-change returns 2.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
MAX_BYTES = 5 * 1024 * 1024


def _load_json(path: Path) -> Any:
    data = path.read_bytes()
    if len(data) > MAX_BYTES:
        raise ValueError(f"file too large ({len(data)} bytes > {MAX_BYTES}): {path}")
    try:
        return json.loads(data.decode("utf-8"))
    except UnicodeDecodeError as e:
        raise ValueError(f"not UTF-8: {path}: {e}") from e
    except json.JSONDecodeError as e:
        raise ValueError(f"invalid JSON: {path}: {e}") from e


def _index_rules(obj: Any, label: str) -> dict[str, Any]:
    rules = obj.get("rules", obj) if isinstance(obj, dict) else obj
    out: dict[str, Any] = {}
    if isinstance(rules, list):
        for i, r in enumerate(rules):
            if not isinstance(r, dict):
                raise ValueError(f"{label}: rule[{i}] must be an object")
            rid = r.get("id", r.get("rule_id"))
            key = str(rid) if rid is not None and str(rid).strip() else f"__index_{i}"
            if key in out:
                raise ValueError(f"{label}: duplicate rule id {key!r}")
            out[key] = r
        return out
    if isinstance(rules, dict):
        for k, v in rules.items():
            key = str(k)
            if key in out:
                raise ValueError(f"{label}: duplicate rule id {key!r}")
            out[key] = v
        return out
    raise ValueError(f"{label}: expected rules list/object")


def diff(a: Any, b: Any) -> dict[str, Any]:
    ia, ib = _index_rules(a, "baseline"), _index_rules(b, "candidate")
    keys = sorted(set(ia) | set(ib))
    added: list[str] = []
    removed: list[str] = []
    changed: list[dict[str, Any]] = []
    for k in keys:
        if k not in ia:
            added.append(k)
        elif k not in ib:
            removed.append(k)
        elif ia[k] != ib[k]:
            changed.append({"id": k, "before": ia[k], "after": ib[k]})
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": not (added or removed or changed),
        "summary": {"added": len(added), "removed": len(removed), "changed": len(changed), "baseline": len(ia), "candidate": len(ib)},
        "added": added,
        "removed": removed,
        "changed": changed,
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Diff two rule JSON snapshots (stdlib-only).")
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    ap.add_argument("--fail-on-change", action="store_true", help="exit 2 when drift is detected")
    ap.add_argument("--json-out", help="write full JSON report to this path")
    args = ap.parse_args(argv[1:])
    try:
        base = _load_json(Path(args.baseline))
        cand = _load_json(Path(args.candidate))
        d = diff(base, cand)
    except Exception as e:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    payload = json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(payload, encoding="utf-8")
        tmp.replace(out)
    print(payload, end="")
    if args.fail_on_change and not d["ok"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
