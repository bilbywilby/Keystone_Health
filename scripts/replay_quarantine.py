#!/usr/bin/env python3
"""Replay/sanitize a quarantine or EOB text/JSONL file in bounded chunks (stdlib-only).

Fail-closed on missing/oversized input. Never writes outside explicit --out path.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA_VERSION = "1.0"
MAX_BYTES = 5 * 1024 * 1024
DEFAULT_PREVIEW = 5
# Invisible/format chars commonly seen in OCR/PDF copy-paste; keep \n\r\t.
INVISIBLE = {
    "\u200b", "\u200c", "\u200d", "\u200e", "\u200f",
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
    "\u2066", "\u2067", "\u2068", "\u2069",
    "\ufeff", "\u00ad",
}


def scrub_line(s: str) -> tuple[str, list[str]]:
    reasons = []
    cleaned = []
    for ch in s:
        if ch in INVISIBLE:
            reasons.append(f"U+{ord(ch):04X}")
            continue
        cat = ch
        # strip other Cc except tab
        o = ord(ch)
        if o < 32 and ch not in ("\t",):
            reasons.append(f"CTRL:U+{o:04X}")
            continue
        cleaned.append(ch)
    return "".join(cleaned), sorted(set(reasons))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Bounded replay/scrub for quarantined text/JSONL.")
    ap.add_argument("input")
    ap.add_argument("--max-lines", type=int, default=5000)
    ap.add_argument("--max-bytes", type=int, default=MAX_BYTES)
    ap.add_argument("--preview", type=int, default=DEFAULT_PREVIEW)
    ap.add_argument("--out", help="write cleaned lines as JSONL to this path")
    args = ap.parse_args(argv[1:])
    p = Path(args.input)
    try:
        raw = p.read_bytes()
    except Exception as e:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    if len(raw) > args.max_bytes:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": f"input too large ({len(raw)} bytes > {args.max_bytes})"}, ensure_ascii=False), file=sys.stderr)
        return 1
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if args.max_lines < 0 or args.preview < 0:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": "max-lines/preview must be >= 0"}, ensure_ascii=False), file=sys.stderr)
        return 1
    out_rows = []
    changed = 0
    reasons_count: dict[str, int] = {}
    out_f = None
    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        out_f = outp.open("w", encoding="utf-8")
    try:
        for i, line in enumerate(lines[: args.max_lines], start=1):
            cleaned, reasons = scrub_line(line)
            if reasons:
                changed += 1
                for r in reasons:
                    reasons_count[r] = reasons_count.get(r, 0) + 1
            row = {"line": i, "changed": bool(reasons), "reasons": reasons, "cleaned": cleaned}
            if out_f:
                out_f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if len(out_rows) < args.preview:
                out_rows.append(row)
    finally:
        if out_f:
            out_f.close()
    result = {
        "schema_version": SCHEMA_VERSION,
        "ok": True,
        "file": str(p),
        "bytes": len(raw),
        "lines_seen": min(len(lines), args.max_lines),
        "lines_total": len(lines),
        "changed_lines": changed,
        "reason_counts": dict(sorted(reasons_count.items())),
        "preview": out_rows,
        "truncated": len(lines) > args.max_lines,
    }
    if args.out:
        result["out"] = args.out
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
