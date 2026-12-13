#!/usr/bin/env python3
"""Independent MPFS payment calculator from CMS CSVs.

Stdlib only, does not import the rate registry, and fails loud on header
drift.  Prints ``paid=`` values that can be pasted into the golden fixture,
and optionally records source-file SHA-256 provenance.

Usage:
  python3 scripts/cms_golden_calc.py PPRRVU.csv GPCI.csv \
      --state PA --loc 01 --codes 99213 99214 [--pw floor|nofloor] [--out extract.json]
"""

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


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def sha256_file(path: str) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def load(path: str, is_header) -> tuple[list[str], list[list[str]]]:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    for index, row in enumerate(rows):
        header = [norm(cell) for cell in row]
        if row and is_header(header):
            return header, rows[index + 1 :]
    sys.exit(f"{path}: header row not found")


def column(header: list[str], path: str, what: str, predicate) -> int:
    hits = [i for i, name in enumerate(header) if predicate(name)]
    if len(hits) != 1:
        sys.exit(f"{path}: need one column for {what}, got {len(hits)}; headers={header}")
    return hits[0]


def num(raw: str) -> D | None:
    try:
        return D(raw.strip())
    except InvalidOperation:
        return None


def atomic_write_json(path: str, payload: dict) -> str:
    target = os.path.abspath(path)
    parent = os.path.dirname(target) or "."
    os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".golden_", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, target)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pprrvu")
    parser.add_argument("gpci")
    parser.add_argument("--state", required=True)
    parser.add_argument("--loc", required=True)
    parser.add_argument("--codes", nargs="+", required=True)
    parser.add_argument("--pw", choices=["floor", "nofloor"])
    parser.add_argument("--out")
    args = parser.parse_args(argv)

    gh, grows = load(
        args.gpci,
        lambda h: any("locality" in c for c in h) and any("gpci" in c for c in h),
    )
    pw = [i for i, name in enumerate(gh) if "pwgpci" in name]
    if len(pw) > 1:
        if not args.pw:
            sys.exit(
                f"multiple PW GPCI columns {[gh[i] for i in pw]}; pass --pw floor|nofloor"
            )
        pw = [i for i in pw if ("without" in gh[i]) == (args.pw == "nofloor")]
    if len(pw) != 1:
        sys.exit("could not resolve a single PW GPCI column")
    c_state = column(gh, args.gpci, "state", lambda h: h == "state")
    c_loc = column(gh, args.gpci, "locality number", lambda h: h == "localitynumber")
    c_pe = column(gh, args.gpci, "PE GPCI", lambda h: h.endswith("pegpci"))
    c_mp = column(gh, args.gpci, "MP GPCI", lambda h: h.endswith("mpgpci"))
    need = max(c_state, c_loc, c_pe, c_mp, pw[0])
    matches = [
        row
        for row in grows
        if len(row) > need
        and row[c_state].strip().upper() == args.state.upper()
        and row[c_loc].strip().lstrip("0") == args.loc.lstrip("0")
    ]
    if len(matches) != 1:
        sys.exit(f"locality match count = {len(matches)} (want 1)")
    gpci = {
        "pw": num(matches[0][pw[0]]),
        "pe": num(matches[0][c_pe]),
        "mp": num(matches[0][c_mp]),
    }
    if None in gpci.values():
        sys.exit(f"non-numeric GPCI: {gpci}")

    hh, prows = load(args.pprrvu, lambda h: h[0] == "hcpcs")
    spec = {
        "code": lambda h: h == "hcpcs",
        "mod": lambda h: h == "mod",
        "work": lambda h: h == "workrvu",
        "nf": lambda h: h == "nonfacpervu",
        "fa": lambda h: h == "facilitypervu",
        "mp": lambda h: h == "mprvu",
        "cf": lambda h: h in ("convfactor", "conversionfactor"),
    }
    ix = {key: column(hh, args.pprrvu, key, pred) for key, pred in spec.items()}

    def q(value: D) -> D:
        return value.quantize(D("0.01"), ROUND_HALF_UP)

    wanted = set(args.codes)
    rows_out: list[dict] = []
    seen: set[str] = set()
    for row in prows:
        if len(row) <= max(ix.values()) or row[ix["code"]].strip() not in wanted:
            continue
        code = row[ix["code"]].strip()
        mod = row[ix["mod"]].strip()
        seen.add(code)
        work, mp, cf = num(row[ix["work"]]), num(row[ix["mp"]]), num(row[ix["cf"]])
        for setting, key in (("nonfac", "nf"), ("fac", "fa")):
            pe = num(row[ix[key]])
            if None in (work, mp, cf, pe):
                sys.exit(
                    f"{code}-{mod or '--'} {setting}: non-numeric RVU or conversion factor"
                )
            raw = (work * gpci["pw"] + pe * gpci["pe"] + mp * gpci["mp"]) * cf
            paid = q(raw)
            print(
                f"{code}-{mod or '--'} {setting:<6} w={work} pe={pe} mp={mp} "
                f"cf={cf} raw={raw:.6f} paid={paid}"
            )
            rows_out.append(
                {
                    "code": code,
                    "mod": mod,
                    "setting": setting,
                    "work": str(work),
                    "pe": str(pe),
                    "mp": str(mp),
                    "cf": str(cf),
                    "pw_mode": args.pw or "default",
                    "raw": str(raw),
                    "paid": str(paid),
                }
            )

    missing = sorted(wanted - seen)
    if missing:
        sys.exit(f"codes not found: {missing}")

    if args.out:
        summary = {
            "pprrvu_path": str(args.pprrvu),
            "gpci_path": str(args.gpci),
            "pprrvu_sha256": sha256_file(args.pprrvu),
            "gpci_sha256": sha256_file(args.gpci),
            "state": args.state,
            "loc": args.loc.strip(),
            "pw_mode": args.pw or "default",
            "gpci": {key: str(value) for key, value in gpci.items()},
            "rows": rows_out,
        }
        written = atomic_write_json(args.out, summary)
        print(f"wrote {written} (mode 0600)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
