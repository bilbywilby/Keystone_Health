#!/usr/bin/env python3
"""Shadow diff: compare two rule JSON files and report structural deltas (stdlib-only)."""
from __future__ import annotations
import json, sys
from pathlib import Path

def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))

def index_rules(obj):
    rules = obj.get("rules", obj) if isinstance(obj, dict) else obj
    if isinstance(rules, list):
        return {str(r.get("id") or r.get("rule_id") or i): r for i, r in enumerate(rules)}
    if isinstance(rules, dict):
        return {str(k): v for k, v in rules.items()}
    return {}

def diff(a, b):
    ia, ib = index_rules(a), index_rules(b)
    keys = sorted(set(ia) | set(ib))
    out = {"added": [], "removed": [], "changed": []}
    for k in keys:
        if k not in ia: out["added"].append(k)
        elif k not in ib: out["removed"].append(k)
        elif ia[k] != ib[k]: out["changed"].append({"id": k, "before": ia[k], "after": ib[k]})
    out["summary"] = {k: len(v) for k, v in out.items() if isinstance(v, list)}
    return out

def main(argv):
    if len(argv) < 3 or argv[1] in ("-h","--help"):
        print("Usage: rules_shadow_diff.py <baseline.json> <candidate.json> [--fail-on-change]"); return 0 if len(argv)>1 else 1
    base, cand = load(Path(argv[1])), load(Path(argv[2]))
    d = diff(base, cand)
    print(json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True))
    if "--fail-on-change" in argv and (d["added"] or d["removed"] or d["changed"]):
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
