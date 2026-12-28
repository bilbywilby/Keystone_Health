#!/usr/bin/env python3
"""Statute-of-limitations interval (earliest/latest) calculator (stdlib-only)."""
from __future__ import annotations
import json, sys
from datetime import date, timedelta
from pathlib import Path

def _d(s): return date.fromisoformat(s)

def pa_5525a_interval(service_date: str, notice_date: str|None=None, mail_offset_days: int=5, tolling_days: int=0):
    svc = _d(service_date)
    base_years = 4  # PA written contract default context; caller must verify
    earliest = svc.replace(year=svc.year + base_years) + timedelta(days=max(0, mail_offset_days))
    latest = earliest + timedelta(days=max(0, tolling_days))
    notice = _d(notice_date) if notice_date else None
    return {
        "anchor_service_date": service_date,
        "notice_date": notice_date,
        "mail_offset_days": mail_offset_days,
        "tolling_days": tolling_days,
        "earliest_expiry": earliest.isoformat(),
        "latest_expiry": latest.isoformat(),
        "review_required": True,
        "note": "Informational interval only; verify statute/contract/tolling for the actual claim."
    }

def main(argv):
    if len(argv) < 2 or argv[1] in ("-h","--help"):
        print("Usage: sol_interval.py <service_date YYYY-MM-DD> [notice_date] [mail_offset_days] [tolling_days]"); return 0 if len(argv)>1 else 1
    svc = argv[1]
    notice = argv[2] if len(argv) > 2 and argv[2] not in ("","-") else None
    mail = int(argv[3]) if len(argv) > 3 else 5
    toll = int(argv[4]) if len(argv) > 4 else 0
    print(json.dumps(pa_5525a_interval(svc, notice, mail, toll), indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
