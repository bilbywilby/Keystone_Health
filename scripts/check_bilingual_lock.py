#!/usr/bin/env python3
"""Verify EN/ES clause parity by clause ID (stdlib-only)."""
from __future__ import annotations
import json, sys
from pathlib import Path

def load(path: Path):
    obj = json.loads(path.read_text(encoding="utf-8"))
    # accept {"clauses": [{"id","en","es",...}]} or {id: {"en","es"}}
    if isinstance(obj, dict) and isinstance(obj.get("clauses"), list):
        return {str(c["id"]): c for c in obj["clauses"] if isinstance(c, dict) and "id" in c}
    if isinstance(obj, dict):
        return {str(k): v for k,v in obj.items()}
    raise ValueError("unsupported clause format")

def check(clauses: dict) -> list[str]:
    errs = []
    for cid, c in clauses.items():
        if not isinstance(c, dict): errs.append(f"{cid}: not an object"); continue
        en = (c.get("en") or "").strip()
        es = (c.get("es") or "").strip()
        if not en: errs.append(f"{cid}: missing en")
        if not es: errs.append(f"{cid}: missing es")
    return errs

def main(argv):
    if len(argv) < 2 or argv[1] in ("-h","--help"):
        print("Usage: check_bilingual_lock.py <clauses.json>"); return 0 if len(argv)>1 else 1
    clauses = load(Path(argv[1]))
    errs = check(clauses)
    print(json.dumps({"clauses": len(clauses), "errors": errs, "ok": not errs}, indent=2, ensure_ascii=False))
    return 1 if errs else 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
