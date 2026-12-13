#!/usr/bin/env python3
"""Smoke test: build payload, run keystone_gate ingest, report exit code."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def coerce_set_value(raw: str):
    """Accept JSON literals (int/bool/null/object/array/number); fall back to string."""
    try:
        return json.loads(raw)
    except Exception:
        return raw


def parse_set_args(items: list[str]) -> dict[str, object]:
    out: dict[str, object] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"--set expects KEY=VAL, got: {item!r}")
        key, val = item.split("=", 1)
        if not key:
            raise ValueError(f"--set key must not be empty: {item!r}")
        out[key] = coerce_set_value(val)
    return out


def build_payload(workdir: Path, overrides: dict[str, object], drops: set[str]) -> Path:
    src = workdir / "demo.txt"
    src_bytes = b"demo"
    payload: dict[str, object] = {
        "evidence_uid": "TEST-0001",
        "retention_class": "standard",
        "source_path": str(src),
        "sha256": hashlib.sha256(src_bytes).hexdigest(),
        "collected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    payload.update(overrides)
    for key in drops:
        payload.pop(key, None)

    # Only materialize demo.txt when the payload still references it as source_path.
    # This keeps --drop source_path / missing-source tests unambiguous.
    if payload.get("source_path") == str(src):
        src.write_bytes(src_bytes)

    p = workdir / "payload.json"
    p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return p


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("subcmd", nargs="?", default="ingest")
    ap.add_argument("--gate", default="scripts/keystone_gate.py")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VAL")
    ap.add_argument("--drop", action="append", default=[], metavar="KEY")
    ap.add_argument("--timeout", type=float, default=30.0)
    args = ap.parse_args(argv)

    gate = Path(args.gate)
    if not gate.is_file():
        print(f"missing: {gate}", file=sys.stderr)
        return 2

    try:
        overrides = parse_set_args(args.set)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as td:
        workdir = Path(td)
        payload_path = build_payload(workdir, overrides, set(args.drop))
        try:
            r = subprocess.run(
                [sys.executable, str(gate), args.subcmd, str(payload_path)],
                capture_output=True,
                text=True,
                timeout=args.timeout,
            )
        except subprocess.TimeoutExpired as e:
            if e.stdout:
                sys.stdout.write(e.stdout if isinstance(e.stdout, str) else e.stdout.decode())
            if e.stderr:
                sys.stderr.write(e.stderr if isinstance(e.stderr, str) else e.stderr.decode())
            print(f"exit=124 timeout after {args.timeout}s", file=sys.stderr)
            return 124

    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    print(f"exit={r.returncode}")
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
