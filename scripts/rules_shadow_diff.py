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


def _sha256_bytes(b: bytes) -> str:
    import hashlib
    return hashlib.sha256(b).hexdigest()


def diff(a: Any, b: Any, *, baseline_name: str = "", candidate_name: str = "", baseline_sha256: str = "", candidate_sha256: str = "") -> dict[str, Any]:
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
    out = {
        "schema_version": SCHEMA_VERSION,
        "ok": not (added or removed or changed),
        "summary": {"added": len(added), "removed": len(removed), "changed": len(changed), "baseline": len(ia), "candidate": len(ib)},
        "added": added,
        "removed": removed,
        "changed": changed,
        "human_review_required": bool(added or removed or changed),
    }
    if baseline_name: out["baseline"] = baseline_name
    if candidate_name: out["candidate"] = candidate_name
    if baseline_sha256: out["baseline_sha256"] = baseline_sha256
    if candidate_sha256: out["candidate_sha256"] = candidate_sha256
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Diff two rule JSON snapshots (stdlib-only).")
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    ap.add_argument("--fail-on-change", action="store_true", help="exit 2 when drift is detected")
    ap.add_argument("--json-out", help="write full JSON report to this path")
    ap.add_argument("--report-out", help="alias for --json-out")
    args = ap.parse_args(argv[1:])
    try:
        bpath, cpath = Path(args.baseline), Path(args.candidate)
        braw, craw = bpath.read_bytes(), cpath.read_bytes()
        if len(braw) > MAX_BYTES or len(craw) > MAX_BYTES:
            raise ValueError("file too large")
        base = json.loads(braw.decode("utf-8"))
        cand = json.loads(craw.decode("utf-8"))
        d = diff(base, cand, baseline_name=str(bpath), candidate_name=str(cpath), baseline_sha256=_sha256_bytes(braw), candidate_sha256=_sha256_bytes(craw))
    except Exception as e:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    payload = json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    out_path = args.json_out or args.report_out
    if out_path:
        out = Path(out_path)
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
