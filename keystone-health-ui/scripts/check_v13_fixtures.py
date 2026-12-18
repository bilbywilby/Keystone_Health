#!/usr/bin/env python3
"""Reject unsafe numeric encodings in v1.3 fixtures.

Rules (no rounding, ever):
- Binary floats (JSON numbers with a fraction, or NaN/Infinity) are rejected
  everywhere: money must be integer cents or a decimal string.
- Monetary values (keys ending in _USD, or containing AMOUNT / COST / SHARE /
  PAID / ALLOWED / BILLED / BALANCE / DEDUCTIBLE) that are decimal strings must
  have at most two decimal places.
- Everything else is walked recursively through objects and arrays.

Usage: check_v13_fixtures.py <file-or-dir> [...]
Exit codes: 0 clean, 1 violations, 2 usage error.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

MONEY_KEY = re.compile(r"(_USD$|AMOUNT|COST|SHARE|PAID|ALLOWED|BILLED|BALANCE|DEDUCTIBLE)", re.I)
DECIMAL_TEXT = re.compile(r"^-?\d+(\.\d+)?$")
SUFFIXES = {".json", ".jsonl"}


def check_money_text(raw: str) -> str | None:
    """Returns an error message, or None when the value is acceptable."""
    text = raw.strip().replace(",", "").removeprefix("$")
    if not DECIMAL_TEXT.match(text):
        return f"monetary value {raw!r} is not a decimal number"
    if "." in text:
        fraction = text.split(".", 1)[1]
        if len(fraction) > 2:
            return f"monetary value {raw!r} has {len(fraction)} decimal places (max 2, no rounding)"
    return None


def walk(value, path: str, key: str | None, errors: list[str]) -> None:
    if isinstance(value, float):
        errors.append(f"{path}: binary float {value!r} is not allowed (use integer cents or a decimal string)")
        if math.isnan(value) or math.isinf(value):
            errors.append(f"{path}: non-finite number is not allowed")
        return
    if isinstance(value, dict):
        for k in sorted(value):
            walk(value[k], f"{path}.{k}" if path else k, k, errors)
        return
    if isinstance(value, list):
        for i, item in enumerate(value):
            walk(item, f"{path}[{i}]", key, errors)
        return
    if isinstance(value, str) and key is not None and MONEY_KEY.search(key):
        problem = check_money_text(value)
        if problem:
            errors.append(f"{path}: {problem}")


def check_text(text: str, label: str) -> list[str]:
    errors: list[str] = []
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        return [f"{label}: invalid JSON: {exc}"]
    walk(payload, label, None, errors)
    return errors


def check_file(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"{path}: cannot read: {exc}"]
    if path.suffix == ".jsonl":
        for no, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            errors.extend(check_text(line, f"{path}:{no}"))
    else:
        errors.extend(check_text(text, str(path)))
    return errors


def iter_targets(args: list[str]) -> list[Path]:
    targets: list[Path] = []
    for raw in args:
        path = Path(raw)
        if path.is_symlink():
            raise ValueError(f"refusing symlink: {path}")
        if path.is_dir():
            for child in sorted(path.rglob("*")):
                if child.is_symlink():
                    raise ValueError(f"refusing symlink: {child}")
                if child.is_file() and child.suffix in SUFFIXES:
                    targets.append(child)
        elif path.is_file():
            targets.append(path)
        else:
            raise FileNotFoundError(f"target not found: {path}")
    return targets


def main(argv: list[str]) -> int:
    if "--help" in argv or "-h" in argv or not argv[1:]:
        print(__doc__.strip())
        return 0 if argv[1:] else 2
    try:
        targets = iter_targets(argv[1:])
    except (ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    total = 0
    for target in targets:
        for error in check_file(target):
            print(error)
            total += 1
    print(f"check_v13_fixtures: {len(targets)} file(s), {total} violation(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
