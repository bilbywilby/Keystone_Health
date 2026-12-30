#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from med_audit.ncci_ptp_index import parse_ptp_rows  # noqa: E402


def sha256_path(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Verify/hash a CMS NCCI PTP ZIP and report deterministic metadata")
    p.add_argument("--zip", type=Path, required=True)
    p.add_argument("--setting", choices=["practitioner", "hospital"], required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--expected-sha256", default="", help="Optional expected SHA-256 hex")
    p.add_argument("--out", type=Path, default=None)
    args = p.parse_args(argv)

    if not args.zip.is_file():
        print(json.dumps({"ok": False, "error": "zip_not_found"}))
        return 2
    digest = sha256_path(args.zip)
    size = args.zip.stat().st_size
    names: list[str] = []
    row_count = 0
    with zipfile.ZipFile(args.zip, "r") as zf:
        for name in sorted(zf.namelist()):
            names.append(name)
            lower = name.lower()
            if not (lower.endswith(".txt") or lower.endswith(".csv")):
                continue
            raw = zf.read(name).decode("utf-8", errors="replace")
            first = raw.splitlines()[0] if raw.splitlines() else ""
            delim = "\t" if "\t" in first else ","
            import csv, io
            rows = csv.reader(io.StringIO(raw), delimiter=delim)
            row_count += len(parse_ptp_rows(rows, setting=args.setting, version=args.version))
    ok = True
    errors: list[str] = []
    if args.expected_sha256 and digest.lower() != args.expected_sha256.strip().lower():
        ok = False
        errors.append("sha256_mismatch")
    payload = {
        "ok": ok,
        "zip": str(args.zip),
        "sha256": digest,
        "size_bytes": size,
        "setting": args.setting,
        "version": args.version,
        "member_names": names,
        "parsed_row_count": row_count,
        "errors": errors,
    }
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
