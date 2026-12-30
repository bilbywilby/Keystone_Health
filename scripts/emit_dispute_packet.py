#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from med_audit.dispute_packet import compile_from_audit_report, write_dispute_packet_jsonl  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Emit a validated dispute_packet.jsonl from an audit report JSON")
    p.add_argument("report_json", type=Path, help="Audit report JSON (engine output)")
    p.add_argument("--out", type=Path, required=True, help="Output .jsonl path")
    p.add_argument("--coverage-context", choices=["SELF_PAY_CASH", "OUT_OF_NETWORK_NSA", "UNKNOWN"], default="SELF_PAY_CASH")
    p.add_argument("--patient-id", default="", help="Patient/account identifier to HMAC (not emitted raw)")
    p.add_argument("--claim-id", default="", help="Claim identifier to HMAC (defaults to report case_id)")
    p.add_argument("--salt-env", default="PA_AUDIT_SALT", help="Env var containing HMAC salt")
    p.add_argument("--created-utc", default="2026-01-01T00:00:00Z")
    args = p.parse_args(argv)

    report = json.loads(args.report_json.read_text(encoding="utf-8"))
    if isinstance(report, list):
        report = report[0] if report else {}
    if not isinstance(report, dict):
        raise SystemExit("report JSON must be an object or list containing an object")

    salt_val = os.environ.get(args.salt_env, "")
    salt = salt_val.encode("utf-8") if salt_val else b"keystone-local-default-salt"
    patient_id = args.patient_id or str(report.get("case_id") or "unknown-patient")
    claim_id = args.claim_id or str(report.get("case_id") or "unknown-claim")
    records = compile_from_audit_report(
        report, created_utc=args.created_utc, salt=salt,
        patient_id=patient_id, claim_id=claim_id, coverage_context=args.coverage_context,
    )
    write_dispute_packet_jsonl(str(args.out), records)
    vr = validate_jsonl_lines([json.dumps(r, separators=(",", ":")) for r in records])
    print(json.dumps({"ok": vr.ok, "out": str(args.out), "errors": [e.code for e in vr.errors]}, indent=2))
    return 0 if vr.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
