#!/usr/bin/env python3
"""Parse GPCI rows from a CMS RVU26A ZIP and verify against seeded fixtures.

Zero-dependency stdlib parser. Confirms real PA locality GPCI values from the
CMS GPCI2026.csv inside rvu26a-updated-12-29-2025.zip.

Notes:
- Medicare PFS GPCI localities (e.g. PA 01/99) are not the same as ACA/CCIIO
  PA rating areas (RA1-RA9). This script maps PA localities to our RA fixture.
- Work GPCI uses the "with 1.0 floor" column (CMS policy).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import zipfile
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


def _to_decimal(val: Any) -> Decimal | None:
    if val is None:
        return None
    text = str(val).strip().replace(",", "")
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def _norm(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


def _find_gpci_member(zf: zipfile.ZipFile) -> str:
    candidates = [
        n for n in zf.namelist()
        if not n.endswith("/") and "gpci" in Path(n).name.lower()
        and Path(n).suffix.lower() in {".csv", ".txt"}
    ]
    if not candidates:
        raise FileNotFoundError(f"No GPCI CSV/TXT member found; members={zf.namelist()}")
    candidates.sort(key=lambda n: (0 if n.lower().endswith(".csv") else 1, n.lower()))
    return candidates[0]


def _parse_gpci_rows(text: str, *, state_filter: str | None = "PA") -> dict[str, dict[str, Decimal]]:
    """Return GPCI rows keyed by normalized locality code.

    If state_filter is provided, only rows matching that state are returned and
    keyed by locality number (zfilled to 2). If state_filter is None, all rows
    are returned keyed by locality number (zfilled to 7 when digit-only).
    """
    lines = text.splitlines()
    header_idx = None
    for i, line in enumerate(lines):
        low = line.lower()
        if ("locality number" in low or "locality name" in low or "locality code" in low) and "gpci" in low:
            header_idx = i
            break
    if header_idx is None:
        for i, line in enumerate(lines):
            low = line.lower()
            if "locality" in low and ("work gpci" in low or "pw gpci" in low or "pe gpci" in low):
                header_idx = i
                break
    if header_idx is None:
        raise ValueError("Could not find GPCI header row")
    reader = csv.DictReader(io.StringIO("\n".join(lines[header_idx:])))
    if not reader.fieldnames:
        raise ValueError("GPCI file has no header row")
    hmap = {_norm(h): h for h in reader.fieldnames if h}

    def pick(*keys: str) -> str | None:
        for k in keys:
            if k in hmap:
                return hmap[k]
        return None

    state_col = pick("state")
    loc_col = pick("localitynumber", "localitycode", "locality", "loccode", "localityid")
    work_col = pick("2026pwgpciwith10floor", "pwgpciwith10floor", "workgpci", "pwgpci", "2026pwgpciwithout10floor")
    pe_col = pick("2026pegpci", "pegpci", "practiceexpensegpci", "pe")
    mp_col = pick("2026mpgpci", "mpgpci", "malpracticegpci", "pligpci", "mp")
    if not (loc_col and work_col and pe_col and mp_col):
        raise ValueError(f"Unrecognized GPCI columns: {reader.fieldnames}")
    if state_filter and not state_col:
        state_filter = None

    rows: dict[str, dict[str, Decimal]] = {}
    for raw in reader:
        if state_filter and state_col:
            state = (raw.get(state_col) or "").strip().upper()
            if state != state_filter.upper():
                continue
        loc = (raw.get(loc_col) or "").strip()
        if not loc:
            continue
        work = _to_decimal(raw.get(work_col))
        pe = _to_decimal(raw.get(pe_col))
        mp = _to_decimal(raw.get(mp_col))
        if work is None or pe is None or mp is None:
            continue
        if state_filter:
            key = loc.zfill(2) if loc.isdigit() else loc
        else:
            key = loc.zfill(7) if loc.isdigit() and len(loc) < 7 else loc
        rows[key] = {"work": work, "pe": pe, "mp": mp}
    return rows


def _extract_pa_gpci_from_csv(text: str) -> dict[str, dict[str, Decimal]]:
    return _parse_gpci_rows(text, state_filter="PA")


def _load_ra_fixture(fixture_path: Path) -> dict[str, dict[str, Decimal]]:
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    gpci_root = payload.get("gpci", payload)
    year_map = gpci_root.get("2026", gpci_root)
    if not isinstance(year_map, dict):
        raise ValueError(f"Unexpected GPCI fixture shape in {fixture_path}")
    out: dict[str, dict[str, Decimal]] = {}
    for k, v in year_map.items():
        if not isinstance(v, dict):
            continue
        work = _to_decimal(v.get("work", v.get("work_gpci")))
        pe = _to_decimal(v.get("pe", v.get("pe_gpci")))
        mp = _to_decimal(v.get("mp", v.get("mp_gpci")))
        if work is not None and pe is not None and mp is not None:
            out[str(k)] = {"work": work, "pe": pe, "mp": mp}
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zip", required=True, type=Path, help="Path to RVU26A ZIP archive")
    p.add_argument("--fixture", type=Path, default=Path("data/reference/gpci_by_rating_area.json"))
    p.add_argument("--tolerance", default="0.000", help="Allowed absolute Decimal difference per component")
    p.add_argument("--localities", nargs="*", default=[], help="Optional locality codes to compare (default: all fixture keys)")
    args = p.parse_args(argv)

    tol = Decimal(args.tolerance)
    errors: list[str] = []
    member_name = ""

    with zipfile.ZipFile(args.zip, "r") as zf:
        member_name = _find_gpci_member(zf)
        text = zf.read(member_name).decode("utf-8-sig", errors="replace")
        # Parse all rows (no state filter) for generic locality comparison; also PA-specific.
        all_rows = _parse_gpci_rows(text, state_filter=None)
        pa_rows = {k: v for k, v in all_rows.items() if k in ("01", "99")} or _extract_pa_gpci_from_csv(text)

    # Real-data PA anchor check (when PA rows present).
    expected_pa = {
        "01": {"work": Decimal("1.018"), "pe": Decimal("1.041"), "mp": Decimal("1.193")},
        "99": {"work": Decimal("1.000"), "pe": Decimal("0.918"), "mp": Decimal("0.945")},
    }
    pa_present = any(k in pa_rows for k in expected_pa)
    if pa_present:
        for loc, comps in expected_pa.items():
            if loc not in pa_rows:
                errors.append(f"missing_in_archive:PA_{loc}")
                continue
            for comp, exp in comps.items():
                act = pa_rows[loc][comp]
                if abs(act - exp) > tol:
                    errors.append(f"drift:PA_{loc}:{comp}:archive={act}:expected={exp}")

    fixture_result = None
    if args.fixture.exists():
        seeded = _load_ra_fixture(args.fixture)
        keys = list(seeded.keys())
        is_ra_fixture = bool(keys) and all(k.upper().startswith("RA") for k in keys)
        if is_ra_fixture and pa_present:
            ra_map = {"RA8": "01"}
            for ra in [f"RA{i}" for i in range(1, 10) if i != 8]:
                ra_map[ra] = "99"
            for ra, loc in ra_map.items():
                if ra not in seeded:
                    errors.append(f"missing_in_fixture:{ra}")
                    continue
                if loc not in pa_rows:
                    errors.append(f"missing_in_archive:PA_{loc}")
                    continue
                for comp in ("work", "pe", "mp"):
                    exp = pa_rows[loc][comp]
                    act = seeded[ra][comp]
                    if abs(act - exp) > tol:
                        errors.append(f"fixture_drift:{ra}:{comp}:fixture={act}:archive={exp}")
            fixture_result = {"fixture": str(args.fixture), "mode": "ra_to_pa_locality", "checked_rating_areas": sorted(ra_map.keys())}
        else:
            # Generic locality-code keyed fixture.
            targets = args.localities or sorted(seeded.keys())
            for loc in targets:
                norm_loc = loc.zfill(7) if loc.isdigit() and len(loc) < 7 else loc
                if norm_loc not in seeded:
                    errors.append(f"missing_in_fixture:{loc}")
                    continue
                if norm_loc not in all_rows:
                    errors.append(f"missing_in_archive:{norm_loc}")
                    continue
                for comp in ("work", "pe", "mp"):
                    exp_val = seeded[norm_loc][comp]
                    act_val = all_rows[norm_loc][comp]
                    if abs(act_val - exp_val) > tol:
                        errors.append(f"drift:{norm_loc}:{comp}:archive={act_val}:fixture={exp_val}")
            fixture_result = {"fixture": str(args.fixture), "mode": "locality_codes", "checked_localities": targets}
    else:
        fixture_result = {"fixture": str(args.fixture), "skipped": "fixture not present (gitignored/local)"}

    report = {
        "ok": len(errors) == 0,
        "archive": str(args.zip),
        "member": member_name,
        "pa_localities_from_archive": {k: {c: str(v) for c, v in vv.items()} for k, vv in pa_rows.items()},
        "expected_pa_localities": {k: {c: str(v) for c, v in vv.items()} for k, vv in expected_pa.items()},
        "fixture_check": fixture_result,
        "errors": errors,
    }
    print(json.dumps(report, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
