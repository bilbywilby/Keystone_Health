#!/usr/bin/env python3
"""Zero-dependency curses TUI and non-interactive checker for DevHound brand assets."""

from __future__ import annotations

import argparse
import curses
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str  # OK, WARN, FAIL, MISSING
    summary: str
    details: tuple[str, ...]
    checked_at: str

    def to_dict(self, *, strict: bool = False) -> dict[str, object]:
        failing_statuses = {"FAIL", "MISSING", "WARN"} if strict else {"FAIL", "MISSING"}
        return {
            "name": self.name,
            "status": self.status,
            "ok": self.status not in failing_statuses,
            "summary": self.summary,
            "details": list(self.details),
            "checked_at": self.checked_at,
        }


@dataclass(frozen=True)
class MenuAction:
    key: str
    title: str
    description: str
    handler: Callable[["MenuState"], str]


class MenuState:
    def __init__(self, home: Path, workspace: Path) -> None:
        self.home = home
        self.workspace = workspace
        self.ez_brand_dir = Path(os.environ.get("EZ_BRAND_DIR", home / "Ez_Brand"))
        self.audit_script = Path(
            os.environ.get("DEVHOUND_AUDIT_SCRIPT", home / "bin" / "audit-brand-assets.sh")
        )
        self.deploy_script = Path(
            os.environ.get("DEVHOUND_DEPLOY_SCRIPT", home / "bin" / "ez-brand-repo.sh")
        )
        self.audit_result: CheckResult | None = None
        self.last_status: str = "Ready. Press [r] to refresh audit, [Enter] to run, [q] to quit."
        self.log_lines: list[str] = []

    def set_status(self, message: str) -> None:
        self.last_status = message
        ts = time.strftime("%H:%M:%S")
        self.log_lines.append(f"[{ts}] {message}")
        self.log_lines = self.log_lines[-200:]


def _run_cmd(args: list[str], cwd: Path | None = None, timeout: int = 20) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        combined = "\n".join(
            line.rstrip()
            for line in (proc.stdout + "\n" + proc.stderr).splitlines()
            if line.strip()
        )
        return proc.returncode, combined
    except FileNotFoundError:
        return 127, f"Executable not found: {args[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"Command timed out after {timeout}s: {' '.join(args)}"
    except OSError as exc:
        return 1, f"OS error running {' '.join(args)}: {exc}"


def run_brand_asset_audit(state: MenuState) -> CheckResult:
    now = time.strftime("%H:%M:%S")
    if state.audit_script.is_symlink():
        return CheckResult(
            name="Brand Asset Audit",
            status="MISSING",
            summary=f"Script is a symlink, refused: {state.audit_script}",
            details=(
                f"Refusing to run the audit through a symlink: {state.audit_script}",
                f"EZ_BRAND_DIR: {state.ez_brand_dir}",
            ),
            checked_at=now,
        )
    if not state.audit_script.is_file():
        return CheckResult(
            name="Brand Asset Audit",
            status="MISSING",
            summary=f"Script missing: {state.audit_script}",
            details=(
                f"Expected audit script at: {state.audit_script}",
                f"EZ_BRAND_DIR: {state.ez_brand_dir}",
            ),
            checked_at=now,
        )

    runner = shutil.which("bash") or "/data/data/com.termux/files/usr/bin/bash"
    if not Path(runner).exists():
        runner = "sh"

    rc, output = _run_cmd([runner, str(state.audit_script)], cwd=state.workspace)
    lines = tuple(output.splitlines()) if output else ("No output returned.",)

    has_missing = any("[MISSING]" in line for line in lines)
    has_stale = any("[STALE]" in line for line in lines)

    if rc != 0 or has_missing:
        status = "FAIL"
    elif has_stale:
        status = "WARN"
    else:
        status = "OK"

    summary = f"exit={rc} | {'issues detected' if status != 'OK' else 'all audited targets OK'}"
    return CheckResult(
        name="Brand Asset Audit",
        status=status,
        summary=summary,
        details=lines,
        checked_at=now,
    )


def refresh_all_checks(state: MenuState) -> str:
    state.audit_result = run_brand_asset_audit(state)
    msg = f"Refreshed audit — Assets: {state.audit_result.status} ({state.audit_result.summary})"
    state.set_status(msg)
    return msg


def checks_failed(state: MenuState, *, strict: bool = False) -> bool:
    failing_statuses = {"FAIL", "MISSING", "WARN"} if strict else {"FAIL", "MISSING"}
    if state.audit_result is not None and state.audit_result.status in failing_statuses:
        return True
    return False


def build_json_report(state: MenuState, *, strict: bool = False) -> dict[str, object]:
    audit_dict = state.audit_result.to_dict(strict=strict) if state.audit_result else None
    failed = checks_failed(state, strict=strict)
    return {
        "ok": not failed,
        "strict": strict,
        "exit_code": 1 if failed else 0,
        "workspace": str(state.workspace),
        "ez_brand_dir": str(state.ez_brand_dir),
        "audit_script": str(state.audit_script),
        "checks": {
            "brand_asset_audit": audit_dict,
        },
    }


def deploy_dry_run(state: MenuState) -> str:
    if not state.deploy_script.is_file():
        msg = f"Deploy script missing: {state.deploy_script}"
        state.set_status(msg)
        return msg
    runner = shutil.which("bash") or "/data/data/com.termux/files/usr/bin/bash"
    rc, output = _run_cmd(
        [runner, str(state.deploy_script), "--with-meta", str(state.workspace)],
        cwd=state.workspace,
    )
    state.log_lines.extend(output.splitlines())
    state.log_lines = state.log_lines[-200:]
    msg = f"Dry-run deploy finished (exit={rc}) for {state.workspace}"
    state.set_status(msg)
    return msg


def deploy_apply_workspace(state: MenuState) -> str:
    if not state.deploy_script.is_file():
        msg = f"Deploy script missing: {state.deploy_script}"
        state.set_status(msg)
        return msg
    runner = shutil.which("bash") or "/data/data/com.termux/files/usr/bin/bash"
    rc, output = _run_cmd(
        [runner, str(state.deploy_script), "--apply", "--with-meta", str(state.workspace)],
        cwd=state.workspace,
    )
    state.log_lines.extend(output.splitlines())
    state.log_lines = state.log_lines[-200:]
    state.audit_result = run_brand_asset_audit(state)
    msg = f"Applied brand assets to {state.workspace} (exit={rc}); re-audited: {state.audit_result.status}"
    state.set_status(msg)
    return msg


def show_palette_and_rules(state: MenuState) -> str:
    lines = [
        "--- DevHound Palette & Trademark Rules ---",
        "Mascot: Husky head + intact 'D' collar tag (min clear space >= 1/3 'D' height)",
        "Palette: #000000 (black), #FFFFFF (white), #6d4aff (purple), #808080 (gray)",
        "Contrast: >= 4.5:1 (WCAG 2.1 AA) | POSIX: 0700 dirs, 0600 files",
    ]
    state.log_lines.extend(lines)
    state.log_lines = state.log_lines[-200:]
    msg = "Displayed DevHound palette and trademark clear-space rules in log pane."
    state.set_status(msg)
    return msg


def build_actions() -> list[MenuAction]:
    return [
        MenuAction(
            "1",
            "Run Brand Asset Audit (audit-brand-assets.sh)",
            "Check SHA-256 digests, [OK]/[STALE]/[MISSING] states, and git status",
            lambda s: _single_audit_action(s),
        ),
        MenuAction(
            "2",
            "Refresh Audit Status",
            "Re-run brand asset audit now",
            refresh_all_checks,
        ),
        MenuAction(
            "3",
            "Dry-Run Asset & Metadata Deploy (--with-meta)",
            "Preview ez-brand-repo.sh changes on current workspace without writing",
            deploy_dry_run,
        ),
        MenuAction(
            "4",
            "Apply Brand Assets & Metadata (--apply --with-meta)",
            "Copy logo (0600) and .brand/ metadata into current workspace, then audit",
            deploy_apply_workspace,
        ),
        MenuAction(
            "5",
            "View Palette & Clear-Space Spec",
            "Print approved hex codes, 'D' tag clear space, and compliance rules to log",
            show_palette_and_rules,
        ),
    ]


def _single_audit_action(state: MenuState) -> str:
    state.audit_result = run_brand_asset_audit(state)
    state.log_lines.extend(state.audit_result.details)
    state.log_lines = state.log_lines[-200:]
    msg = f"{state.audit_result.name}: {state.audit_result.status} ({state.audit_result.summary})"
    state.set_status(msg)
    return msg


def _init_colors() -> dict[str, int]:
    pairs = {"normal": 0, "accent": 0, "ok": 0, "warn": 0, "fail": 0, "dim": 0}
    if not curses.has_colors():
        return pairs
    curses.start_color()
    try:
        curses.use_default_colors()
    except curses.error:
        pass

    curses.init_pair(1, curses.COLOR_WHITE, curses.COLOR_BLACK)
    curses.init_pair(2, curses.COLOR_MAGENTA, curses.COLOR_BLACK)
    curses.init_pair(3, curses.COLOR_GREEN, curses.COLOR_BLACK)
    curses.init_pair(4, curses.COLOR_YELLOW, curses.COLOR_BLACK)
    curses.init_pair(5, curses.COLOR_RED, curses.COLOR_BLACK)
    curses.init_pair(6, curses.COLOR_CYAN, curses.COLOR_BLACK)

    pairs["normal"] = curses.color_pair(1)
    pairs["accent"] = curses.color_pair(2) | curses.A_BOLD
    pairs["ok"] = curses.color_pair(3) | curses.A_BOLD
    pairs["warn"] = curses.color_pair(4) | curses.A_BOLD
    pairs["fail"] = curses.color_pair(5) | curses.A_BOLD
    pairs["dim"] = curses.color_pair(6)
    return pairs


def _status_attr(status: str | None, colors: dict[str, int]) -> int:
    if status == "OK":
        return colors["ok"]
    if status == "WARN":
        return colors["warn"]
    if status in ("FAIL", "MISSING"):
        return colors["fail"]
    return colors["dim"]


def _safe_addstr(win: curses.window, y: int, x: int, text: str, attr: int = 0) -> None:
    max_y, max_x = win.getmaxyx()
    if y < 0 or y >= max_y or x >= max_x:
        return
    avail = max_x - x - 1
    if avail <= 0:
        return
    try:
        win.addnstr(y, x, text, avail, attr)
    except curses.error:
        pass


def _draw_ui(
    stdscr: curses.window,
    state: MenuState,
    actions: list[MenuAction],
    selected: int,
    colors: dict[str, int],
) -> None:
    stdscr.erase()
    height, width = stdscr.getmaxyx()

    if height < 14 or width < 48:
        _safe_addstr(stdscr, 0, 0, "Terminal too small. Resize to at least 48x14.", colors["warn"])
        stdscr.refresh()
        return

    _safe_addstr(stdscr, 0, 1, "DEVHOUND TUI  [D]  Brand Asset Control Menu", colors["accent"])
    _safe_addstr(stdscr, 1, 1, f"Workspace: {state.workspace}", colors["dim"])

    audit = state.audit_result
    a_stat = audit.status if audit else "PENDING"
    a_sum = audit.summary if audit else "not checked"

    _safe_addstr(stdscr, 3, 1, "Assets : ", colors["normal"])
    _safe_addstr(stdscr, 3, 10, f"[{a_stat}]", _status_attr(a_stat, colors))
    _safe_addstr(stdscr, 3, 10 + len(a_stat) + 3, a_sum, colors["normal"])

    menu_start = 5
    _safe_addstr(
        stdscr,
        menu_start,
        1,
        f"Actions (Up/Down or j/k, 1-{len(actions)}, Enter to run, r to refresh, q to quit):",
        colors["accent"],
    )
    for idx, act in enumerate(actions):
        row = menu_start + 1 + idx
        if row >= height - 6:
            break
        is_sel = idx == selected
        prefix = " > " if is_sel else "   "
        row_attr = (colors["accent"] | curses.A_REVERSE) if is_sel else colors["normal"]
        line = f"{prefix}[{act.key}] {act.title} — {act.description}"
        _safe_addstr(stdscr, row, 1, line, row_attr)

    log_top = min(menu_start + len(actions) + 2, height - 5)
    if log_top < height - 2:
        _safe_addstr(stdscr, log_top, 1, "Recent Check & Command Output:", colors["dim"])
        avail_rows = height - log_top - 3
        visible_logs = state.log_lines[-avail_rows:] if avail_rows > 0 else []
        for offset, ltext in enumerate(visible_logs):
            attr = colors["normal"]
            if "[FAIL]" in ltext or "[MISSING]" in ltext or "exit=1" in ltext or "exit=127" in ltext:
                attr = colors["fail"]
            elif "[STALE]" in ltext or "WARN" in ltext:
                attr = colors["warn"]
            elif "[OK]" in ltext:
                attr = colors["ok"]
            _safe_addstr(stdscr, log_top + 1 + offset, 2, ltext, attr)

    _safe_addstr(stdscr, height - 2, 1, state.last_status, colors["dim"])
    _safe_addstr(stdscr, height - 1, 1, "Palette: #000000 / #FFFFFF / #6d4aff / #808080", colors["dim"])
    stdscr.refresh()


def _curses_main(stdscr: curses.window, state: MenuState) -> int:
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    stdscr.keypad(True)

    colors = _init_colors()
    actions = build_actions()
    selected = 0

    refresh_all_checks(state)

    while True:
        _draw_ui(stdscr, state, actions, selected, colors)
        ch = stdscr.getch()

        if ch == curses.KEY_RESIZE:
            continue
        if ch in (ord("q"), ord("Q")):
            return 0
        if ch in (ord("r"), ord("R")):
            refresh_all_checks(state)
            continue
        if ch in (curses.KEY_UP, ord("k")):
            selected = (selected - 1) % len(actions)
            continue
        if ch in (curses.KEY_DOWN, ord("j")):
            selected = (selected + 1) % len(actions)
            continue
        if ch in (10, 13, curses.KEY_ENTER):
            actions[selected].handler(state)
            continue
        if ord("1") <= ch <= ord(str(len(actions))):
            idx = ch - ord("1")
            selected = idx
            actions[idx].handler(state)
            continue


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="devhound-menu",
        description="DevHound brand asset TUI and non-interactive checker.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Run brand audit non-interactively, emit JSON to stdout, and exit non-zero on failures.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat WARN statuses (such as [STALE] assets) as failures in non-interactive modes.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    home = Path.home()
    workspace = Path.cwd()
    state = MenuState(home=home, workspace=workspace)

    if args.json:
        refresh_all_checks(state)
        payload = build_json_report(state, strict=args.strict)
        print(json.dumps(payload, indent=2))
        return 1 if checks_failed(state, strict=args.strict) else 0

    if not sys.stdin.isatty() or not sys.stdout.isatty():
        refresh_all_checks(state)
        print(state.last_status)
        if state.audit_result:
            item = state.audit_result
            print(f"\n== {item.name} [{item.status}] ({item.summary}) ==")
            for d in item.details:
                print(f"  {d}")
        return 1 if checks_failed(state, strict=args.strict) else 0

    return curses.wrapper(_curses_main, state)


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main(sys.argv[1:]))
