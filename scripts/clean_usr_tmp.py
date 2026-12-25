#!/usr/bin/env python3
"""Dry-run first cleaner for stale Termux /usr/tmp scratch artifacts."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
import time
from pathlib import Path

PROTECTED_NAMES = frozenset({".X11-unix", ".XIM-unix", "MANIFEST.sha256"})


def resolve_tmp_root() -> Path:
    prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        return Path(env_tmp)
    return Path(prefix) / "tmp"


def is_protected(entry: Path) -> bool:
    if entry.name in PROTECTED_NAMES:
        return True
    if entry.is_symlink():
        return True
    try:
        st = entry.lstat()
    except OSError:
        return True
    if stat.S_ISSOCK(st.st_mode) or stat.S_ISFIFO(st.st_mode) or stat.S_ISBLK(st.st_mode) or stat.S_ISCHR(st.st_mode):
        return True
    return False


def collect_stale_entries(root: Path, max_age_hours: float) -> list[tuple[Path, int, float]]:
    if not root.exists() or not root.is_dir():
        return []
    cutoff = time.time() - (max_age_hours * 3600.0)
    stale: list[tuple[Path, int, float]] = []

    try:
        entries = sorted(root.iterdir(), key=lambda p: p.name)
    except OSError:
        return []

    for entry in entries:
        if is_protected(entry):
            continue
        try:
            st = entry.lstat()
        except OSError:
            continue
        if st.st_mtime >= cutoff:
            continue

        if entry.is_dir():
            size_bytes = _dir_size_bytes(entry)
        else:
            size_bytes = st.st_size
        age_hours = (time.time() - st.st_mtime) / 3600.0
        stale.append((entry, size_bytes, age_hours))

    return stale


def _dir_size_bytes(path: Path) -> int:
    total = 0
    for cur_root, dirs, files in os.walk(path, topdown=True, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(cur_root) / d).is_symlink()]
        for name in files:
            fp = Path(cur_root) / name
            try:
                st = fp.lstat()
                if not stat.S_ISLNK(st.st_mode):
                    total += st.st_size
            except OSError:
                continue
    return total


def _human_bytes(num: int) -> str:
    units = ("B", "KB", "MB", "GB")
    val = float(num)
    for unit in units:
        if val < 1024.0 or unit == units[-1]:
            return f"{val:.1f} {unit}" if unit != "B" else f"{num} B"
        val /= 1024.0
    return f"{num} B"


def _delete_entry(entry: Path) -> tuple[bool, str]:
    try:
        if entry.is_symlink():
            return False, "skipped symlink"
        if entry.is_dir():
            shutil.rmtree(entry, ignore_errors=False)
        else:
            entry.unlink()
        return True, "deleted"
    except Exception as exc:
        return False, str(exc)


def main() -> int:
    parser = argparse.ArgumentParser(description="Dry-run and confirmed cleanup for stale /usr/tmp entries.")
    parser.add_argument("--root", type=Path, default=resolve_tmp_root(), help="Target tmp directory")
    parser.add_argument("--hours", type=float, default=24.0, help="Age threshold in hours (default: 24)")
    parser.add_argument("--apply", action="store_true", help="Prompt for explicit DELETE confirmation after dry-run")
    args = parser.parse_args()

    root = args.root
    stale = collect_stale_entries(root, args.hours)

    print(f"Target: {root} | Threshold: >{args.hours:g}h | Mode: {'CONFIRM_APPLY' if args.apply else 'DRY_RUN'}")
    if not stale:
        print("No stale scratch artifacts found.")
        return 0

    total_bytes = 0
    for entry, size_bytes, age_hours in stale:
        total_bytes += size_bytes
        kind = "dir" if entry.is_dir() else "file"
        print(f"  [{kind}] {entry}  size={_human_bytes(size_bytes)}  age={age_hours:.1f}h")

    print(f"Total candidates: {len(stale)} ({_human_bytes(total_bytes)})")

    if not args.apply:
        print("Dry-run only. Re-run with --apply to be prompted for explicit confirmation.")
        return 0

    if not sys.stdin.isatty():
        print("Refusing deletion without interactive TTY confirmation.", file=sys.stderr)
        return 2

    reply = input("Type DELETE to permanently remove the listed artifacts: ").strip()
    if reply != "DELETE":
        print("Aborted; nothing deleted.")
        return 1

    removed = 0
    failed = 0
    for entry, _, _ in stale:
        ok, status = _delete_entry(entry)
        if ok:
            removed += 1
        else:
            failed += 1
            print(f"  [error] {entry}: {status}", file=sys.stderr)

    print(f"Cleanup complete: removed={removed}, failed={failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
