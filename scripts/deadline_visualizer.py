#!/usr/bin/env python3
"""
Deadline Countdown & "Clock Trap" Visualizer
Renders side-by-side Material 3 timeline bars comparing Notice-Date Clocks
(PA DHS/CAO) vs. 5-Day Mail-Receipt Clocks (Original Medicare), flagging
aid-paid-pending cutoffs in amber/red before the effective action date.

Pure Python stdlib - no GUI toolkit required. Outputs ANSI-styled text bars
or JSON data for frontend rendering.
"""

import sys
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ──────────────────────────────────────────────────────────────────────
# Clock configuration per program
# ──────────────────────────────────────────────────────────────────────
CLOCK_CONFIGS: Dict[str, Dict[str, Any]] = {
    "pa_ma_appeal": {
        "name": "PA DHS / Medical Assistance",
        "notice_clock_days": 30,
        "notice_clock_label": "Notice-Date Clock",
        "mail_clock_days": 5,
        "mail_clock_label": "5-Day Mail-Receipt",
        "aid_paid_pending_days": 15,
        "color_notice": "green",
        "color_mail": "blue",
        "color_amber": "yellow",
        "color_red": "red",
    },
    "medicare_original": {
        "name": "Original Medicare",
        "notice_clock_days": 120,
        "notice_clock_label": "MAC Clock",
        "mail_clock_days": 5,
        "mail_clock_label": "5-Day Mail-Receipt",
        "aid_paid_pending_days": 0,
        "color_notice": "blue",
        "color_mail": "purple",
        "color_amber": "orange",
        "color_red": "red",
    },
    "pid_external_review": {
        "name": "PID External Review",
        "notice_clock_days": 45,
        "notice_clock_label": "QIC Clock",
        "mail_clock_days": 5,
        "mail_clock_label": "5-Day Mail-Receipt",
        "aid_paid_pending_days": 10,
        "color_notice": "green",
        "color_mail": "cyan",
        "color_amber": "yellow",
        "color_red": "red",
    },
}

# ──────────────────────────────────────────────────────────────────────
# ANSI color codes for terminal bars
# ──────────────────────────────────────────────────────────────────────
ANSI_COLORS: Dict[str, str] = {
    "green": "\033[32m",
    "blue": "\033[34m",
    "yellow": "\033[33m",
    "red": "\033[31m",
    "orange": "\033[38;5;208m",
    "purple": "\033[35m",
    "cyan": "\033[36m",
    "reset": "\033[0m",
    "bold": "\033[1m",
}

# ──────────────────────────────────────────────────────────────────────
# Bar rendering: convert days to visual bar characters
# ──────────────────────────────────────────────────────────────────────
BAR_BLOCK = "█"
BAR_EMPTY = "░"
BAR_WIDTH = 40

# ──────────────────────────────────────────────────────────────────────
# Core: Compute clock status for a given program and dates
# ──────────────────────────────────────────────────────────────────────
def compute_clock_status(
    program: str,
    notice_date: str,
    receipt_date: str | None = None,
    reference_date: str | None = None,
) -> Dict[str, Any]:
    """Compute the status of both clocks for a given program."""
    config = CLOCK_CONFIGS.get(program)
    if not config:
        raise ValueError(f"Unknown program: {program}")

    notice = datetime.strptime(notice_date, "%Y-%m-%d").date()
    today = date.today()

    # --- Notice-Date Clock ---
    notice_deadline = notice + timedelta(days=config["notice_clock_days"])
    notice_elapsed = (today - notice).days
    notice_total = config["notice_clock_days"]
    notice_percent = (notice_elapsed / notice_total * 100) if notice_total > 0 else 0
    notice_expired = today > notice_deadline

    # --- 5-Day Mail-Receipt Clock ---
    if receipt_date:
        receipt = datetime.strptime(receipt_date, "%Y-%m-%d").date()
    else:
        receipt = notice + timedelta(days=5)
    mail_deadline = receipt + timedelta(days=config["mail_clock_days"])
    mail_elapsed = (today - receipt).days
    mail_total = config["mail_clock_days"]
    mail_percent = (mail_elapsed / mail_total * 100) if mail_total > 0 else 0
    mail_expired = today > mail_deadline

    # --- Aid Paid Pending ---
    aid_cutoff = notice + timedelta(days=config["aid_paid_pending_days"])
    aid_pending = today < aid_cutoff
    aid_expired = today >= aid_cutoff

    # --- Clock Trap analysis ---
    clock_trap_active = program == "pa_ma_appeal" and receipt_date is None

    return {
        "program": program,
        "notice_date": notice_date,
        "reference_date": reference_date or today.isoformat(),
        "notice_clock": {
            "deadline": notice_deadline.isoformat(),
            "elapsed_days": notice_elapsed,
            "total_days": notice_total,
            "percent": round(notice_percent, 1),
            "expired": notice_expired,
            "status": "EXPIRED" if notice_expired else ("WARNING" if notice_percent > 80 else "OK"),
        },
        "mail_receipt_clock": {
            "receipt_date": receipt.isoformat(),
            "deadline": mail_deadline.isoformat(),
            "elapsed_days": mail_elapsed,
            "total_days": mail_total,
            "percent": round(mail_percent, 1),
            "expired": mail_expired,
            "status": "EXPIRED" if mail_expired else ("WARNING" if mail_percent > 80 else "OK"),
        },
        "aid_paid_pending": {
            "cutoff": aid_cutoff.isoformat(),
            "elapsed_days": (today - notice).days if notice else 0,
            "total_days": config["aid_paid_pending_days"],
            "pending": aid_pending,
            "expired": aid_expired,
            "status": "EXPIRED" if aid_expired else ("WARNING" if not aid_pending and today > aid_cutoff - 3 else "OK"),
        },
        "clock_trap_active": clock_trap_active,
        "timestamp": today.isoformat(),
    }


# ──────────────────────────────────────────────────────────────────────
# Render: ANSI-styled terminal output
# ──────────────────────────────────────────────────────────────────────
def render_clock_bars(status: Dict[str, Any]) -> str:
    """Render side-by-side Material 3 timeline bars in ANSI."""
    notice = status["notice_clock"]
    mail = status["mail_receipt_clock"]
    program = status["program"]

    lines: List[str] = []
    lines.append(f"\n{'=' * 60}")
    lines.append(f"  Deadline Countdown: {status['program']}")
    lines.append(f"{'=' * 60}")

    # Notice clock bar
    notice_bar = days_to_bar(status["notice_clock"]["elapsed_days"], status["notice_clock"]["total_days"])
    lines.append(f"\n  {ANSI_COLORS['bold']}{ANSI_COLORS['green']}NOTICE-DATE CLOCK\033[0m")
    lines.append(f"    Deadline: {notice['deadline']} ({notice['total_days']} days)")
    lines.append(f"    Elapsed:  {notice['elapsed_days']} days ({notice['percent']}%)")
    lines.append(f"    Status:   {notice['status']}")
    lines.append(f"    Bar:      {notice_bar}")

    # Mail receipt clock bar
    mail_bar = days_to_bar(status["mail_receipt_clock"]["elapsed_days"], status["mail_receipt_clock"]["total_days"])
    lines.append(f"\n  {ANSI_COLORS['bold']}{ANSI_COLORS['blue']}MAIL-RECEIPT CLOCK\033[0m")
    lines.append(f"    Receipt:  {mail['receipt_date']}")
    lines.append(f"    Deadline: {mail['deadline']} ({mail['total_days']} days)")
    lines.append(f"    Elapsed:  {mail['elapsed_days']} days ({mail['percent']}%)")
    lines.append(f"    Status:   {mail['status']}")
    lines.append(f"    Bar:      {mail_bar}")

    # Aid Paid Pending
    aid = status["aid_paid_pending"]
    aid_color = ANSI_COLORS["green"] if aid["pending"] else ANSI_COLORS["red"]
    lines.append(f"\n  {ANSI_COLORS['bold']}AID PAID PENDING\033[0m")
    lines.append(f"    Cutoff:   {aid['cutoff']}")
    lines.append(f"    Status:   {aid['status']} {'🟢 PENDING' if aid['pending'] else '🔴 EXPIRED'}")
    filled = int(40 * (1 if aid["pending"] else 0))
    lines.append(f"    Bar:      {aid_color}{BAR_BLOCK * filled}{ANSI_COLORS['reset']}")

    # Clock Trap warning
    if status["clock_trap_active"]:
        lines.append(f"\n  ⚠️  CLOCK TRAP ACTIVE")
        lines.append(f"   PA DHS runs from notice date; Medicare presumes receipt 5 days")
        lines.append(f"   after notice. This 5-day gap creates different deadline calculi.")

    lines.append(f"\n  Generated: {status['timestamp']}")
    lines.append(f"{'=' * 60}\n")

    return "\n".join(lines)


def days_to_bar(elapsed_days: int, total_days: int, width: int = BAR_WIDTH) -> str:
    """Convert elapsed/total days to a visual ANSI-styled bar."""
    if total_days <= 0:
        return BAR_EMPTY * width

    filled = max(0, min(width, int(width * elapsed_days / max(total_days, 1))))
    empty = width - filled

    if elapsed_days >= total_days:
        color_key = "red"
    elif elapsed_days >= total_days * 0.8:
        color_key = "amber"
    else:
        color_key = "green"

    color_map = {"green": ANSI_COLORS["green"], "amber": ANSI_COLORS["orange"], "red": ANSI_COLORS["red"]}
    filled_bar = color_map[color_key] + BAR_BLOCK * filled + ANSI_COLORS["reset"]
    empty_bar = BAR_EMPTY * empty

    return f"{filled_bar}{empty_bar}"


# ──────────────────────────────────────────────────────────────────────
# CLI entrypoint
# ──────────────────────────────────────────────────────────────────────
def main():
    if len(sys.argv) < 2:
        print("Usage: deadline_visualizer.py <command>")
        print()
        print("Commands:")
        print("  render  <program> <notice_date> [receipt_date] [reference_date]  Render bars")
        print("  status  <program> <notice_date> [receipt_date]                 Compute status only")
        print("  help                                Show this help")
        sys.exit(1)

    command = sys.argv[1]

    if command == "render":
        if len(sys.argv) < 4:
            print("Usage: deadline_visualizer.py render <program> <notice_date> [receipt_date] [reference_date]")
            sys.exit(1)
        program = sys.argv[2]
        notice_date = sys.argv[3]
        receipt_date = sys.argv[4] if len(sys.argv) > 4 else None
        reference_date = sys.argv[5] if len(sys.argv) > 5 else None

        try:
            status = compute_clock_status(program, notice_date, receipt_date, reference_date)
            output = render_clock_bars(status)
            print(output)
        except ValueError as e:
            print(f"Error: {e}")
            sys.exit(1)

    elif command == "status":
        if len(sys.argv) < 4:
            print("Usage: deadline_visualizer.py status <program> <notice_date> [receipt_date]")
            sys.exit(1)
        program = sys.argv[2]
        notice_date = sys.argv[3]
        receipt_date = sys.argv[4] if len(sys.argv) > 4 else None

        try:
            status = compute_clock_status(program, notice_date, receipt_date)
            notice = status["notice_clock"]
            mail = status["mail_receipt_clock"]
            print(f"Program: {status['program']}")
            print(f"Notice-Date Clock: {notice['elapsed_days']}/{notice['total_days']} days ({notice['percent']}%) - {notice['status']}")
            print(f"Mail-Receipt Clock: {mail['elapsed_days']}/{mail['total_days']} days ({mail['percent']}%) - {mail['status']}")
            print(f"Clock Trap Active: {status['clock_trap_active']}")
        except ValueError as e:
            print(f"Error: {e}")
            sys.exit(1)

    elif command == "help":
        print("""Deadline Visualizer Commands:

  render <program> <notice_date> [receipt_date] [reference_date]
    Render side-by-side Material 3 timeline bars.

  status <program> <notice_date> [receipt_date]
    Compute and display clock status (text only).

  help
    Show this help.

Programs:
  pa_ma_appeal   - PA DHS / Medical Assistance (30-day notice clock)
  medicare_original - Original Medicare (120-day MAC clock)
  pid_external_review - PID External Review (45-day QIC clock)

Example:
  deadline_visualizer.py render pa_ma_appeal 2026-12-15 2026-12-20
""")

    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()