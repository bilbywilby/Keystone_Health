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

from med_audit.escalation_ledger import append_transition, consolidate_bills, load_ledger  # noqa: E402


def _cmd_append(args: argparse.Namespace) -> int:
    entry = append_transition(
        Path(args.ledger),
        encounter_id=args.encounter_id,
        rating_area=args.rating_area,
        next_state=args.state,
        disputed_cents=int(args.disputed_cents),
        timestamp_utc=args.timestamp_utc,
    )
    print(json.dumps(entry.__dict__, indent=2, sort_keys=True))
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    entries = load_ledger(Path(args.ledger))
    print(json.dumps({"ok": True, "entry_count": len(entries), "last_seq": (entries[-1].seq if entries else 0)}, indent=2))
    return 0


def _cmd_consolidate(args: argparse.Namespace) -> int:
    bills = json.loads(Path(args.bills_json).read_text(encoding="utf-8"))
    if isinstance(bills, dict) and "bills" in bills:
        bills = bills["bills"]
    result = consolidate_bills(bills)
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Escalation ledger (append-only, hash-chained)")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("append", help="Append a state transition")
    a.add_argument("--ledger", required=True)
    a.add_argument("--encounter-id", required=True)
    a.add_argument("--rating-area", required=True)
    a.add_argument("--state", required=True)
    a.add_argument("--disputed-cents", required=True, type=int)
    a.add_argument("--timestamp-utc", required=True)
    a.set_defaults(func=_cmd_append)

    v = sub.add_parser("verify", help="Verify/load ledger")
    v.add_argument("--ledger", required=True)
    v.set_defaults(func=_cmd_verify)

    c = sub.add_parser("consolidate", help="Consolidate bills JSON")
    c.add_argument("--bills-json", required=True, help="JSON file: list of {encounter_id,rating_area,disputed_cents}")
    c.add_argument("--out", default="")
    c.set_defaults(func=_cmd_consolidate)

    args = p.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
