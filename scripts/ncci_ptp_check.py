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

from med_audit.ncci_ptp_index import check_pair  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Check an NCCI PTP pair against a local SQLite index")
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--code-a", required=True)
    p.add_argument("--code-b", required=True)
    p.add_argument("--dos", required=True, help="Date of service YYYYMMDD or YYYY-MM-DD")
    p.add_argument("--setting", choices=["practitioner", "hospital"], default="practitioner")
    p.add_argument("--modifiers", default="", help="Comma-separated modifiers")
    args = p.parse_args(argv)
    dos = "".join(ch for ch in args.dos if ch.isdigit())
    mods = [m.strip().upper() for m in args.modifiers.split(",") if m.strip()]
    res = check_pair(args.db, args.code_a, args.code_b, dos, setting=args.setting, modifiers=mods)
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
