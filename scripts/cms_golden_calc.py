#!/usr/bin/env python3
"""Independent MPFS payment calc from CMS CSVs. Stdlib only; fails loud on header drift."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Callable


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def resolve_input_csv(raw_path: str, label: str) -> Path:
    p = Path(raw_path)
    if p.is_symlink():
        sys.exit(f"{label}: refusing symlink input path: {raw_path}")
    resolved = p.resolve(strict=True)
    if not resolved.is_file():
        sys.exit(f"{label}: not a regular file: {resolved}")
    return resolved


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_table(path: Path, is_hdr: Callable[[list[str]], bool]) -> tuple[list[str], list[list[str]]]:
    with path.open("r", newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    for idx, row in enumerate(rows):
        hdr = [norm(cell) for cell in row]
        if row and is_hdr(hdr):
            return hdr, rows[idx + 1 :]
    sys.exit(f"{path}: header row not found")


def find_col(hdr: list[str], path: Path, what: str, pred: Callable[[str], bool]) -> int:
    hits = [i for i, h in enumerate(hdr) if pred(h)]
    if len(hits) != 1:
        sys.exit(f"{path}: need one column for {what}, got {len(hits)}; headers={hdr}")
    return hits[0]


def parse_decimal(raw: str) -> D | None:
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        return D(cleaned)
    except InvalidOperation:
        return None


def atomic_write_json(out_raw: str, payload: dict) -> Path:
    out_path = Path(out_raw)
    if out_path.is_symlink():
        sys.exit(f"--out: refusing symlink target: {out_raw}")
    parent = out_path.resolve().parent
    if not parent.is_dir():
        sys.exit(f"--out: parent directory does not exist: {parent}")

    encoded = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    tmp_path: str | None = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix=".cms_golden_", suffix=".tmp", dir=str(parent))
        try:
            view = memoryview(encoded)
            total = 0
            while total < len(encoded):
                written = os.write(fd, view[total:])
                if written <= 0:
                    raise OSError("short write while writing output JSON")
                total += written
            os.fsync(fd)
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
        os.replace(tmp_path, str(out_path))
        tmp_path = None
        return out_path.resolve()
    finally:
        if tmp_path is not None and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compute MPFS payments from CMS CSVs using Decimal.")
    parser.add_argument("pprrvu", help="Path to CMS PPRRVU CSV")
    parser.add_argument("gpci", help="Path to CMS GPCI CSV")
    parser.add_argument("--state", required=True, help="Two-letter state code (e.g., PA)")
    parser.add_argument("--loc", required=True, help="CMS locality code (e.g., 01)")
    parser.add_argument("--codes", nargs="+", required=True, help="HCPCS codes to extract")
    parser.add_argument("--pw", choices=["floor", "nofloor"], help="Select PW GPCI column when ambiguous")
    parser.add_argument("--out", help="Optional JSON output path (written atomically at 0600)")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    pprrvu_path = resolve_input_csv(args.pprrvu, "pprrvu")
    gpci_path = resolve_input_csv(args.gpci, "gpci")

    gh, grows = load_table(
        gpci_path,
        lambda h: any("locality" in c for c in h) and any("gpci" in c for c in h),
    )
    pw_cols = [i for i, h in enumerate(gh) if "pwgpci" in h]
    if len(pw_cols) > 1:
        if not args.pw:
            sys.exit(f"multiple PW GPCI columns {[gh[i] for i in pw_cols]}; pass --pw floor|nofloor")
        pw_cols = [i for i in pw_cols if ("without" in gh[i]) == (args.pw == "nofloor")]
    if len(pw_cols) != 1:
        sys.exit("could not resolve a single PW GPCI column")

    col_state = find_col(gh, gpci_path, "state", lambda h: h == "state")
    col_loc = find_col(gh, gpci_path, "locality number", lambda h: h == "localitynumber")
    col_pe = find_col(gh, gpci_path, "PE GPCI", lambda h: h.endswith("pegpci"))
    col_mp = find_col(gh, gpci_path, "MP GPCI", lambda h: h.endswith("mpgpci"))
    need_gpci_len = max(col_state, col_loc, col_pe, col_mp, pw_cols[0])

    target_state = args.state.strip().upper()
    target_loc = args.loc.strip().lstrip("0") or "0"
    matches = [
        row
        for row in grows
        if len(row) > need_gpci_len
        and row[col_state].strip().upper() == target_state
        and (row[col_loc].strip().lstrip("0") or "0") == target_loc
    ]
    if len(matches) != 1:
        sys.exit(f"locality match count = {len(matches)} (want 1)")

    gpci = {
        "pw": parse_decimal(matches[0][pw_cols[0]]),
        "pe": parse_decimal(matches[0][col_pe]),
        "mp": parse_decimal(matches[0][col_mp]),
    }
    if None in gpci.values():
        sys.exit(f"non-numeric GPCI: {gpci}")

    hh, prows = load_table(pprrvu_path, lambda h: bool(h) and h[0] == "hcpcs")
    col_spec: dict[str, Callable[[str], bool]] = {
        "code": lambda h: h == "hcpcs",
        "mod": lambda h: h == "mod",
        "work": lambda h: h == "workrvu",
        "nf": lambda h: h == "nonfacpervu",
        "fa": lambda h: h == "facilitypervu",
        "mp": lambda h: h == "mprvu",
        "cf": lambda h: h in ("convfactor", "conversionfactor"),
    }
    ix = {name: find_col(hh, pprrvu_path, name, pred) for name, pred in col_spec.items()}
    need_pprrvu_len = max(ix.values())

    wanted_codes = {c.strip() for c in args.codes}
    quant_cents = lambda val: val.quantize(D("0.01"), ROUND_HALF_UP)
    rows_out: list[dict[str, str]] = []
    seen_codes: set[str] = set()

    for row in prows:
        if len(row) <= need_pprrvu_len:
            continue
        code = row[ix["code"]].strip()
        if code not in wanted_codes:
            continue
        mod = row[ix["mod"]].strip()
        seen_codes.add(code)

        w = parse_decimal(row[ix["work"]])
        mp = parse_decimal(row[ix["mp"]])
        cf = parse_decimal(row[ix["cf"]])

        for setting, pe_key in (("nonfac", "nf"), ("fac", "fa")):
            pe = parse_decimal(row[ix[pe_key]])
            if None in (w, mp, cf, pe):
                print(f"{code}-{mod or '--'} {setting}: n/a")
                continue
            assert w is not None and pe is not None and mp is not None and cf is not None
            assert gpci["pw"] is not None and gpci["pe"] is not None and gpci["mp"] is not None
            raw = (w * gpci["pw"] + pe * gpci["pe"] + mp * gpci["mp"]) * cf
            paid = quant_cents(raw)
            print(
                f"{code}-{mod or '--'} {setting:<6} "
                f"w={w} pe={pe} mp={mp} cf={cf} raw={raw:.6f} paid={paid}"
            )
            rows_out.append(
                {
                    "code": code,
                    "mod": mod,
                    "setting": setting,
                    "work": str(w),
                    "pe": str(pe),
                    "mp": str(mp),
                    "cf": str(cf),
                    "pw_mode": args.pw or "default",
                    "raw": str(raw),
                    "paid": str(paid),
                }
            )

    missing = sorted(wanted_codes - seen_codes)
    if missing:
        sys.exit(f"codes not found: {missing}")

    if args.out:
        summary = {
            "pprrvu_path": str(pprrvu_path),
            "gpci_path": str(gpci_path),
            "pprrvu_sha256": sha256_file(pprrvu_path),
            "gpci_sha256": sha256_file(gpci_path),
            "state": target_state,
            "loc": args.loc.strip(),
            "pw_mode": args.pw or "default",
            "gpci": {k: str(v) for k, v in gpci.items()},
            "rows": rows_out,
        }
        written_path = atomic_write_json(args.out, summary)
        print(f"wrote {written_path} (mode 0600)")


if __name__ == "__main__":
    main()
