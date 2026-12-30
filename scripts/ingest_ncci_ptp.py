#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from med_audit.ncci_ptp_index import ingest_ncci_zip  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Ingest a CMS NCCI PTP ZIP into a local SQLite index")
    p.add_argument("--zip", type=Path, required=True, help="CMS NCCI PTP ZIP file")
    p.add_argument("--db", type=Path, required=True, help="Output SQLite DB path")
    p.add_argument("--setting", choices=["practitioner", "hospital"], required=True)
    p.add_argument("--version", required=True, help="Version label (e.g. v330r0)")
    p.add_argument("--out", type=Path, default=None, help="Optional JSON report output")
    args = p.parse_args(argv)

    if not args.zip.is_file():
        print(json.dumps({"ok": False, "error": "zip_not_found", "zip": str(args.zip)}))
        return 2
    count = ingest_ncci_zip(args.zip, args.db, setting=args.setting, version=args.version)
    payload = {"ok": True, "zip": str(args.zip), "db": str(args.db), "setting": args.setting, "version": args.version, "rows_ingested": count}
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
