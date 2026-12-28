#!/usr/bin/env python3
"""Single-command COB Loop 2430 reconciliation check (stdlib-only).

Runs balanced fixtures (must be zero-variance), runs mutated fixtures (must
emit expected failure codes), and optionally writes a JSONL hash-chained
violation ledger for the mutated case.

Exit codes: 0 pass, 2 invariant/gate failure, 1 usage/internal.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.cob_fixtures import (  # noqa: E402
    make_3payer_balanced_claim,
    make_split_recoupment_claim,
    mutate_svd_paid,
)
from src.cob_ledger import write_violations_jsonl  # noqa: E402
from src.cob_disclosure import write_disclosure_packet  # noqa: E402
from src.cob_reconcile import (  # noqa: E402
    ERR_CLAIM_BALANCE,
    ERR_LINE_BALANCE,
    reconcile_claim,
)


def _read_salt(path_str: str) -> bytes | None:
    if not path_str:
        return None
    p = Path(path_str)
    if p.is_symlink():
        raise ValueError("Refusing symlink salt file")
    salt = p.read_bytes().strip()
    if len(salt) < 16:
        raise ValueError("Salt must be at least 16 bytes")
    return salt


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger-out", default="", help="Optional path to write mutated-violation JSONL")
    ap.add_argument("--salt-file", default="", help="Optional salt file for pseudonymized claim IDs (min 16 bytes; not a symlink)")
    ap.add_argument("--disclosure-out", default="", help="Optional path to write pseudonymized disclosure packet (requires --salt-file)")
    ap.add_argument("--tolerance-cents", type=int, default=0)
    args = ap.parse_args(argv)

    failures: list[str] = []

    for name, claim in [
        ("3payer_balanced", make_3payer_balanced_claim()),
        ("split_recoupment", make_split_recoupment_claim()),
    ]:
        v = reconcile_claim(claim, rounding_tolerance_cents=args.tolerance_cents)
        if v:
            failures.append(f"{name}: expected zero violations, got {[x.code for x in v]}")

    mutated = mutate_svd_paid(make_3payer_balanced_claim(), seed=20261228, delta_cents=250)
    violations = reconcile_claim(mutated, rounding_tolerance_cents=0)
    codes = {v.code for v in violations}
    if ERR_LINE_BALANCE not in codes or ERR_CLAIM_BALANCE not in codes:
        failures.append(f"mutated: expected LINE+CLAIM mismatch, got {sorted(codes)}")

    try:
        salt = _read_salt(args.salt_file)
    except ValueError as e:
        print(json.dumps({"ok": False, "failures": [str(e)]}))
        return 2

    ledger_path = args.ledger_out
    if not ledger_path:
        fd, ledger_path = tempfile.mkstemp(prefix="cob_violations.", suffix=".jsonl")
        os.close(fd)
    final_hash = write_violations_jsonl(violations, ledger_path, salt=salt)
    # keep temp file only when user asked for it; otherwise clean up
    if not args.ledger_out:
        try:
            os.unlink(ledger_path)
        except OSError:
            pass
        ledger_path = ""

    disclosure_meta = None
    if args.disclosure_out:
        if salt is None:
            print(json.dumps({"ok": False, "failures": ["--disclosure-out requires --salt-file"]}))
            return 2
        disclosure_meta = write_disclosure_packet(violations, args.disclosure_out, salt=salt)

    report = {
        "ok": not failures,
        "balanced_cases": ["3payer_balanced", "split_recoupment"],
        "mutated_seed": 20261228,
        "mutated_violation_codes": sorted(codes),
        "mutated_violation_count": len(violations),
        "ledger_final_hash": final_hash,
        "ledger_out": ledger_path,
        "disclosure": disclosure_meta,
        "failures": failures,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
