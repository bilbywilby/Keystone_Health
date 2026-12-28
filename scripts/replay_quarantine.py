#!/usr/bin/env python3
"""Replay/sanitize a quarantine or EOB text file in bounded chunks (stdlib-only)."""
from __future__ import annotations
import json, sys
from pathlib import Path

def scrub_line(s: str) -> str:
    # minimal invisible-char scrub
    return "".join(ch for ch in s if ch not in ("\u200b","\u200c","\u200d","\ufeff"))

def main(argv):
    if len(argv) < 2 or argv[1] in ("-h","--help"):
        print("Usage: replay_quarantine.py <input.txt|jsonl> [--max-lines N]"); return 0 if len(argv)>1 else 1
    p = Path(argv[1])
    max_lines = None
    if "--max-lines" in argv:
        max_lines = int(argv[argv.index("--max-lines")+1])
    out = []
    bad = 0
    for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
        if max_lines and i > max_lines: break
        cleaned = scrub_line(line)
        rec = {"line": i, "changed": cleaned != line, "cleaned": cleaned}
        if cleaned != line: bad += 1
        out.append(rec)
    print(json.dumps({"file": str(p), "lines": len(out), "changed_lines": bad, "preview": out[:5]}, indent=2, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
