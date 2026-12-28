#!/usr/bin/env python3
"""Flag claim amount anomalies (stdlib-only).

Input JSON object with billed_cents, allowed_cents, paid_cents, patient_resp_cents.
Exit 0 when no flags, 2 when flags found, 1 on usage/error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.claim_flags import flag_claim_amounts, summarize_flags  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input_json", nargs="?", help="JSON file (or stdin when omitted)")
    ap.add_argument("--high-oop-pct", type=float, default=0.50)
    ap.add_argument("--low-allowed-ratio", type=float, default=0.50)
    args = ap.parse_args(argv)

    try:
        raw = Path(args.input_json).read_text(encoding="utf-8") if args.input_json else sys.stdin.read()
        obj = json.loads(raw)
        flags = flag_claim_amounts(
            billed_cents=int(obj["billed_cents"]),
            allowed_cents=int(obj["allowed_cents"]),
            paid_cents=int(obj["paid_cents"]),
            patient_resp_cents=int(obj["patient_resp_cents"]),
            high_oop_pct=args.high_oop_pct,
            low_allowed_ratio=args.low_allowed_ratio,
        )
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1

    out = {"ok": len(flags) == 0, **summarize_flags(flags)}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if not flags else 2


if __name__ == "__main__":
    raise SystemExit(main())
