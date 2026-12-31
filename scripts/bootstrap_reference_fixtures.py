#!/usr/bin/env python3
"""Explicitly seed or refresh local reference fixtures; never called by hooks."""
from __future__ import annotations

import hashlib
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main() -> int:
    os.umask(0o77)
    seed = ROOT / "scripts" / "seed_reference_fixtures.py"
    if not seed.is_file():
        print("bootstrap-reference [FAIL]: seed script missing", file=sys.stderr)
        return 1

    result = subprocess.run([sys.executable, str(seed)], cwd=ROOT, text=True, capture_output=True)
    print(result.stdout, end="")
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        return result.returncode

    integrity = subprocess.run([sys.executable, str(ROOT / "scripts" / "reference_integrity_check.py")], cwd=ROOT)
    if integrity.returncode != 0:
        return integrity.returncode

    print("bootstrap-reference [PASS]: fixtures verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
