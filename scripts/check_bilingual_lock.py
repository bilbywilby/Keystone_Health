#!/usr/bin/env python3
"""Verify EN/ES clause parity by clause ID (stdlib-only).

Fail-closed on malformed input, duplicate IDs, missing translations/placeholders.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
MAX_BYTES = 2 * 1024 * 1024
PLACEHOLDERS = {"TODO", "TBD", "FIXME", "N/A"}


def _load(path: Path) -> dict[str, dict[str, Any]]:
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError(f"file too large ({len(raw)} bytes > {MAX_BYTES})")
    obj = json.loads(raw.decode("utf-8"))
    if isinstance(obj, dict) and isinstance(obj.get("clauses"), list):
        out: dict[str, dict[str, Any]] = {}
        for i, c in enumerate(obj["clauses"]):
            if not isinstance(c, dict) or "id" not in c:
                raise ValueError(f"clause[{i}] missing object/id")
            cid = str(c["id"]).strip()
            if not cid:
                raise ValueError(f"clause[{i}] has empty id")
            if cid in out:
                raise ValueError(f"duplicate clause id {cid!r}")
            out[cid] = c
        return out
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            cid = str(k).strip()
            if not cid:
                raise ValueError("empty clause id")
            if cid in out:
                raise ValueError(f"duplicate clause id {cid!r}")
            if not isinstance(v, dict):
                raise ValueError(f"clause {cid!r} must be an object")
            out[cid] = v
        return out
    raise ValueError("unsupported clause format (expected {clauses:[...]} or {id:{...}})")


def check(clauses: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    errs: list[dict[str, str]] = []
    for cid, c in clauses.items():
        for lang in ("en", "es"):
            val = c.get(lang)
            if not isinstance(val, str) or not val.strip():
                errs.append({"id": cid, "code": f"missing_{lang}", "message": f"{cid}: missing {lang}"})
                continue
            if val.strip().upper() in PLACEHOLDERS:
                errs.append({"id": cid, "code": f"placeholder_{lang}", "message": f"{cid}: placeholder {lang}"})
        en_cits = c.get("citations_en", c.get("citations"))
        es_cits = c.get("citations_es", c.get("citations"))
        if en_cits is not None or es_cits is not None:
            if en_cits != es_cits:
                errs.append({"id": cid, "code": "citation_mismatch", "message": f"{cid}: EN/ES citations differ"})
    return errs


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Check EN/ES clause parity by clause ID.")
    ap.add_argument("clauses_json")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv[1:])
    try:
        clauses = _load(Path(args.clauses_json))
        errs = check(clauses)
    except Exception as e:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    result = {"schema_version": SCHEMA_VERSION, "ok": not errs, "clauses": len(clauses), "errors": errs}
    payload = json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(payload + "\n", encoding="utf-8")
        tmp.replace(out)
    print(payload)
    return 0 if not errs else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
