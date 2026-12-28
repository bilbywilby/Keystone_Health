#!/usr/bin/env python3
"""Zero-dependency JSON pack diff oracle (stdlib-only).

Compares two JSON packs (dicts or lists of dicts keyed by a field) and emits
deterministic JSONL delta records with SHA-256 hashes. No rates are embedded.
Use for GPCI/NCCI/fixture pack diffs (e.g. PY2026 vs PY2027 packs).

Exit codes: 0 no diff (or --allow-diff), 2 diff found, 1 usage/error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


def _sha(obj: Any) -> str:
    canon = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _index_items(data: Any, key: str) -> dict[str, Any]:
    if isinstance(data, dict):
        # if dict of dicts, use top-level keys unless key points inside
        if data and all(isinstance(v, dict) for v in data.values()):
            return {str(k): v for k, v in data.items()}
        return {"__root__": data}
    if isinstance(data, list):
        out: dict[str, Any] = {}
        for i, item in enumerate(data):
            if isinstance(item, dict) and key in item:
                k = str(item[key])
            elif isinstance(item, dict) and "code" in item:
                k = str(item["code"])
            else:
                k = str(i)
            out[k] = item
        return out
    return {"__root__": data}


def diff_packs(old: Any, new: Any, *, key: str = "id") -> list[dict[str, Any]]:
    a = _index_items(old, key)
    b = _index_items(new, key)
    deltas: list[dict[str, Any]] = []
    for k in sorted(set(a) | set(b)):
        if k not in a:
            deltas.append({"kind": "added", "key": k, "new_sha256": _sha(b[k]), "new": b[k]})
        elif k not in b:
            deltas.append({"kind": "removed", "key": k, "old_sha256": _sha(a[k]), "old": a[k]})
        elif _sha(a[k]) != _sha(b[k]):
            deltas.append({
                "kind": "changed",
                "key": k,
                "old_sha256": _sha(a[k]),
                "new_sha256": _sha(b[k]),
                "old": a[k],
                "new": b[k],
            })
    return deltas


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old_json")
    ap.add_argument("new_json")
    ap.add_argument("--key", default="id", help="Key field for list-of-dicts packs")
    ap.add_argument("--jsonl-out", default="", help="Write JSONL deltas here")
    ap.add_argument("--allow-diff", action="store_true", help="Exit 0 even when diffs exist")
    args = ap.parse_args(argv)

    old = json.loads(Path(args.old_json).read_text(encoding="utf-8"))
    new = json.loads(Path(args.new_json).read_text(encoding="utf-8"))
    deltas = diff_packs(old, new, key=args.key)
    if args.jsonl_out:
        out = Path(args.jsonl_out)
        out.write_text("".join(json.dumps(d, sort_keys=True, ensure_ascii=False) + "\n" for d in deltas), encoding="utf-8")
    report = {
        "ok": len(deltas) == 0,
        "old": args.old_json,
        "new": args.new_json,
        "delta_count": len(deltas),
        "kinds": {k: sum(1 for d in deltas if d["kind"] == k) for k in ["added", "removed", "changed"]},
        "old_sha256": _sha(old),
        "new_sha256": _sha(new),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if deltas and not args.allow_diff:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
