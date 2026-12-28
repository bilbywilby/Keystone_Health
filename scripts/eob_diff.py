#!/usr/bin/env python3
"""Zero-dependency EOB/claim ledger diff (JSONL/JSON array) with variance deltas."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"


def load_rows(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    s = text.lstrip()
    if not s:
        return []
    if s.startswith("["):
        obj = json.loads(s)
        if not isinstance(obj, list):
            raise ValueError("JSON input must be an array or JSONL")
        return [r for r in obj if isinstance(r, dict)]
    rows = []
    for i, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        obj = json.loads(line)
        if not isinstance(obj, dict):
            raise ValueError(f"JSONL line {i} must be object")
        rows.append(obj)
    return rows


def key_for(row: dict[str, Any], key_field: str) -> str:
    v = row.get(key_field)
    if v is None:
        return ""
    return str(v)


def num(v: Any) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        t = v.strip().replace("$", "").replace(",", "")
        if not t:
            return None
        try:
            return float(t)
        except ValueError:
            return None
    return None


def diff_rows(old: list[dict[str, Any]], new: list[dict[str, Any]], key_field: str, amount_field: str) -> dict[str, Any]:
    old_map = {key_for(r, key_field): r for r in old if key_for(r, key_field)}
    new_map = {key_for(r, key_field): r for r in new if key_for(r, key_field)}
    old_keys = set(old_map)
    new_keys = set(new_map)
    added = sorted(new_keys - old_keys)
    removed = sorted(old_keys - new_keys)
    common = sorted(old_keys & new_keys)
    changed = []
    total_delta = 0.0
    for k in common:
        o = old_map[k]
        n = new_map[k]
        oa = num(o.get(amount_field))
        na = num(n.get(amount_field))
        delta = None
        if oa is not None and na is not None:
            delta = round(na - oa, 2)
            total_delta += delta
        if o != n:
            changed.append({
                "key": k,
                "amount_old": oa,
                "amount_new": na,
                "amount_delta": delta,
                "fields_changed": sorted(set(o.keys()) | set(n.keys()) - {f for f in set(o.keys()) & set(n.keys()) if o.get(f) == n.get(f)}),
            })
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": True,
        "key_field": key_field,
        "amount_field": amount_field,
        "old_count": len(old),
        "new_count": len(new),
        "added_keys": added,
        "removed_keys": removed,
        "changed": changed,
        "changed_count": len(changed),
        "total_amount_delta": round(total_delta, 2),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Diff two EOB/claim ledgers (stdlib-only).")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--key", default="claim_id")
    ap.add_argument("--amount-field", default="allowed_amount")
    ap.add_argument("--out", default="")
    ap.add_argument("--fail-on-change", action="store_true")
    args = ap.parse_args(argv)

    old_rows = load_rows(Path(args.old))
    new_rows = load_rows(Path(args.new))
    report = diff_rows(old_rows, new_rows, args.key, args.amount_field)
    out = json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
    print(out, end="")
    if args.fail_on_change and (report["added_keys"] or report["removed_keys"] or report["changed"]):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
