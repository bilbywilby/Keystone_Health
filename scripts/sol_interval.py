#!/usr/bin/env python3
"""Statute-of-limitations interval (earliest/latest) calculator (stdlib-only).

Informational only: computes a conservative interval from explicit anchors.
Does NOT determine legal rights. Always review statute/contract/tolling for the actual claim.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta

SCHEMA_VERSION = "1.0"
MAX_OFFSET_DAYS = 3650


def _d(s: str) -> date:
    try:
        return date.fromisoformat(s)
    except Exception as e:
        raise ValueError(f"invalid ISO date {s!r} (expected YYYY-MM-DD): {e}") from e


def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        # Feb 29 -> Feb 28 on non-leap target year
        return d.replace(month=2, day=28, year=d.year + years)


def pa_written_contract_interval(service_date: str, notice_date: str | None = None, mail_offset_days: int = 5, tolling_days: int = 0, base_years: int = 4) -> dict[str, object]:
    svc = _d(service_date)
    notice = _d(notice_date) if notice_date else None
    for name, val in ("mail_offset_days", mail_offset_days), ("tolling_days", tolling_days), ("base_years", base_years):
        if not isinstance(val, int) or val < 0 or val > MAX_OFFSET_DAYS:
            raise ValueError(f"{name} must be an integer 0..{MAX_OFFSET_DAYS}")
    if notice and notice < svc:
        # not fatal; but flag
        pass
    base = _add_years(svc, base_years)
    earliest = base + timedelta(days=mail_offset_days)
    latest = earliest + timedelta(days=tolling_days)
    warnings = []
    if notice and notice < svc:
        warnings.append("notice_date_before_service_date")
    if tolling_days > 0:
        warnings.append("tolling_applied_review_required")
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": True,
        "jurisdiction": "PA",
        "statute_context": "42 Pa.C.S. 5525(a) written-contract baseline (verify applicability)",
        "anchor_service_date": service_date,
        "notice_date": notice_date,
        "base_years": base_years,
        "mail_offset_days": mail_offset_days,
        "tolling_days": tolling_days,
        "base_expiry": base.isoformat(),
        "earliest_expiry": earliest.isoformat(),
        "latest_expiry": latest.isoformat(),
        "interval_days": (latest - earliest).days,
        "warnings": warnings,
        "review_required": True,
        "not_legal_advice": True,
        "note": "Informational interval only; verify statute/contract/tolling/acknowledgments for the actual claim.",
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Compute a conservative SOL interval (informational only).")
    ap.add_argument("service_date", help="YYYY-MM-DD")
    ap.add_argument("notice_date", nargs="?", default=None, help="YYYY-MM-DD or '-'")
    ap.add_argument("mail_offset_days", nargs="?", type=int, default=5)
    ap.add_argument("tolling_days", nargs="?", type=int, default=0)
    ap.add_argument("--base-years", type=int, default=4)
    args = ap.parse_args(argv[1:])
    notice = None if args.notice_date in (None, "", "-") else args.notice_date
    try:
        result = pa_written_contract_interval(args.service_date, notice, args.mail_offset_days, args.tolling_days, args.base_years)
    except Exception as e:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
