"""Curses terminal UI summary viewer for Keystone Health JSONL ledgers."""

from __future__ import annotations

import curses
import json
from pathlib import Path
from typing import Any

RISK_FILTERS: tuple[str, ...] = ("ALL", "RED", "YELLOW", "GREEN")


def load_ledger_records(ledger_path: Path) -> list[dict[str, Any]]:
    """Load non-empty JSON lines from a JSONL audit ledger."""
    if not ledger_path.exists():
        return []
    records: list[dict[str, Any]] = []
    for raw_line in ledger_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line:
            records.append(json.loads(line))
    return records


def filter_records_by_risk(records: list[dict[str, Any]], risk_filter: str) -> list[dict[str, Any]]:
    """Return records matching risk_filter ('ALL', 'RED', 'YELLOW', 'GREEN')."""
    normalized = risk_filter.strip().upper()
    if normalized == "ALL":
        return list(records)
    return [r for r in records if str(r.get("risk_level", "")).strip().upper() == normalized]


def format_finding_summary(record: dict[str, Any]) -> str:
    """Format a compact one-line summary for list rows."""
    claim_id = str(record.get("claim_id", "UNKNOWN"))
    risk = str(record.get("risk_level", "")).upper() or "NONE"
    ra = str(record.get("rating_area", ""))
    cpt = str(record.get("cpt_code", ""))
    billed = float(record.get("billed_amount", 0.0) or 0.0)
    var_pct = float(record.get("variance_pct", 0.0) or 0.0)
    return f"[{risk:6s}] {claim_id:10s} {ra:3s} CPT {cpt:6s} ${billed:8.2f} ({var_pct:+6.1f}%)"


def format_finding_detail_lines(record: dict[str, Any]) -> list[str]:
    """Build wrapped detail lines for the selected ledger finding."""
    claim_id = str(record.get("claim_id", "UNKNOWN"))
    ra = str(record.get("rating_area", ""))
    gpci = float(record.get("gpci_multiplier", 0.0) or 0.0)
    cpt = str(record.get("cpt_code", ""))
    billed = float(record.get("billed_amount", 0.0) or 0.0)
    fmv = float(record.get("fmv_benchmark", 0.0) or 0.0)
    var_pct = float(record.get("variance_pct", 0.0) or 0.0)
    tier = str(record.get("pricing_tier", ""))
    risk = str(record.get("risk_level", "")).upper()
    reasons = record.get("reasons") or []

    lines = [
        f"Claim: {claim_id} | Risk: {risk} | Tier: {tier}",
        f"Rating Area: {ra} (GPCI {gpci:.2f}) | CPT: {cpt}",
        f"Billed: ${billed:.2f} | FMV: ${fmv:.2f} | Variance: {var_pct:+.2f}%",
        "Findings:",
    ]
    if reasons:
        for r in reasons:
            lines.append(f"  - {r}")
    else:
        lines.append("  - No risk flags or violations recorded")
    return lines


def _safe_addstr(win: Any, y: int, x: int, text: str, attr: int = 0) -> None:
    height, width = win.getmaxyx()
    if y < 0 or y >= height or x >= width or width <= 1:
        return
    clipped = text[: max(0, width - x - 1)]
    if clipped:
        win.addstr(y, x, clipped, attr)


def run_ledger_tui(stdscr: Any, records: list[dict[str, Any]], ledger_path: Path) -> None:
    """Interactive curses loop for browsing ledger findings and risk tiers."""
    curses.curs_set(0)
    stdscr.nodelay(False)
    stdscr.keypad(True)

    has_colors = curses.has_colors()
    if has_colors:
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_RED, -1)
        curses.init_pair(2, curses.COLOR_YELLOW, -1)
        curses.init_pair(3, curses.COLOR_GREEN, -1)
        curses.init_pair(4, curses.COLOR_CYAN, -1)

    filter_idx = 0
    selected_idx = 0

    while True:
        current_filter = RISK_FILTERS[filter_idx]
        visible = filter_records_by_risk(records, current_filter)
        if not visible:
            selected_idx = 0
        elif selected_idx >= len(visible):
            selected_idx = len(visible) - 1

        red_total = sum(1 for r in records if str(r.get("risk_level", "")).upper() == "RED")
        yellow_total = sum(1 for r in records if str(r.get("risk_level", "")).upper() == "YELLOW")
        green_total = sum(1 for r in records if str(r.get("risk_level", "")).upper() == "GREEN")

        stdscr.erase()
        height, width = stdscr.getmaxyx()

        header = f"Keystone Health Ledger TUI | Filter: {current_filter} | Total:{len(records)} R:{red_total} Y:{yellow_total} G:{green_total}"
        _safe_addstr(stdscr, 0, 0, header, curses.A_BOLD | (curses.color_pair(4) if has_colors else 0))
        _safe_addstr(stdscr, 1, 0, f"Ledger: {ledger_path}")

        list_top = 3
        detail_lines_count = 7
        list_height = max(1, height - list_top - detail_lines_count - 2)

        start_idx = 0
        if selected_idx >= list_height:
            start_idx = selected_idx - list_height + 1

        if not visible:
            _safe_addstr(stdscr, list_top, 2, f"No claims match risk tier '{current_filter}'.")
        else:
            for offset in range(min(list_height, len(visible) - start_idx)):
                idx = start_idx + offset
                rec = visible[idx]
                row_str = format_finding_summary(rec)
                risk = str(rec.get("risk_level", "")).upper()
                attr = curses.A_REVERSE if idx == selected_idx else 0
                if has_colors:
                    if risk == "RED":
                        attr |= curses.color_pair(1)
                    elif risk == "YELLOW":
                        attr |= curses.color_pair(2)
                    elif risk == "GREEN":
                        attr |= curses.color_pair(3)
                _safe_addstr(stdscr, list_top + offset, 0, row_str, attr)

        detail_top = list_top + list_height + 1
        if detail_top < height - 1:
            _safe_addstr(stdscr, detail_top - 1, 0, "-" * max(1, width - 1))
            if visible:
                for offset, dline in enumerate(format_finding_detail_lines(visible[selected_idx])):
                    if detail_top + offset >= height - 1:
                        break
                    _safe_addstr(stdscr, detail_top + offset, 0, dline)

        footer = "[Up/Down or j/k] Select  [f/Tab] Cycle Risk Tier  [r] Reload  [q] Quit"
        _safe_addstr(stdscr, max(0, height - 1), 0, footer, curses.A_DIM)
        stdscr.refresh()

        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            break
        elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
            if visible:
                selected_idx = min(len(visible) - 1, selected_idx + 1)
        elif key in (curses.KEY_UP, ord("k"), ord("K")):
            if visible:
                selected_idx = max(0, selected_idx - 1)
        elif key in (ord("f"), ord("F"), 9):  # 9 = Tab
            filter_idx = (filter_idx + 1) % len(RISK_FILTERS)
            selected_idx = 0
        elif key in (ord("r"), ord("R")):
            records = load_ledger_records(ledger_path)
            selected_idx = 0


def launch_ledger_tui(ledger_path: Path) -> int:
    """Load records from ledger_path and start the curses viewer."""
    records = load_ledger_records(ledger_path)
    curses.wrapper(run_ledger_tui, records, ledger_path)
    return 0
