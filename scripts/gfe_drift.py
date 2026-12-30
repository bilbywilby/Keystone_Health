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

from med_audit.gfe_adapters import parse_claim_csv, parse_estimate_csv  # noqa: E402
from med_audit.gfe_drift_audit import compute_gfe_drift  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Compute GFE vs billed drift (cents-exact) from CSV inputs")
    p.add_argument("--gfe-csv", type=Path, required=True)
    p.add_argument("--claim-csv", type=Path, required=True)
    p.add_argument("--out", type=Path, default=None)
    args = p.parse_args(argv)

    gfe = parse_estimate_csv(args.gfe_csv)
    claims = parse_claim_csv(args.claim_csv)
    gfe_lines = [(x.code, int((x.expected_amount * 100).to_integral_value())) for x in gfe]
    billed_lines = [(x.code, int((x.billed_amount * 100).to_integral_value())) for x in claims]
    drift = [d.__dict__ for d in compute_gfe_drift(gfe_lines, billed_lines)]
    payload = {"ok": True, "line_count": len(drift), "lines": drift}
    text = json.dumps(payload, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
