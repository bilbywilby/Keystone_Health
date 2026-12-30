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


def _extract_pa_gpci_from_csv(text: str) -> dict[str, dict[str, Decimal]]:
    """Return PA locality GPCI rows keyed by locality number ('01','99')."""
    lines = text.splitlines()
    # skip CMS title lines until header
    header_idx = None
    for i, line in enumerate(lines):
        low = line.lower()
        if ("locality number" in low or "locality name" in low) and "state" in low and "gpci" in low:
            header_idx = i
            break
    if header_idx is None:
        for i, line in enumerate(lines):
            low = line.lower()
            if "locality number" in low and "pe gpci" in low:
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
    loc_col = pick("localitynumber", "localitycode", "locality", "loccode")
    # Prefer work GPCI with 1.0 floor.
    work_col = pick("2026pwgpciwith10floor", "pwgpciwith10floor", "2026pwgpciwithout10floor", "workgpci", "pwgpci")
    pe_col = pick("2026pegpci", "pegpci", "practiceexpensegpci")
    mp_col = pick("2026mpgpci", "mpgpci", "malpracticegpci", "pligpci")
    if not (state_col and loc_col and work_col and pe_col and mp_col):
        raise ValueError(f"Unrecognized GPCI columns: {reader.fieldnames}")

    rows: dict[str, dict[str, Decimal]] = {}
    for raw in reader:
        state = (raw.get(state_col) or "").strip().upper()
        if state != "PA":
            continue
        loc = (raw.get(loc_col) or "").strip()
        if not loc:
            continue
        work = _to_decimal(raw.get(work_col))
        pe = _to_decimal(raw.get(pe_col))
        mp = _to_decimal(raw.get(mp_col))
        if work is None or pe is None or mp is None:
            continue
        rows[loc.zfill(2)] = {"work": work, "pe": pe, "mp": mp}
    return rows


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
    args = p.parse_args(argv)

    tol = Decimal(args.tolerance)
    errors: list[str] = []
    member_name = ""

    with zipfile.ZipFile(args.zip, "r") as zf:
        member_name = _find_gpci_member(zf)
        text = zf.read(member_name).decode("utf-8-sig", errors="replace")
        pa_rows = _extract_pa_gpci_from_csv(text)

    expected_pa = {
        "01": {"work": Decimal("1.018"), "pe": Decimal("1.041"), "mp": Decimal("1.193")},
        "99": {"work": Decimal("1.000"), "pe": Decimal("0.918"), "mp": Decimal("0.945")},
    }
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
        # RA8 maps to PA 01 (Philadelphia); other RAs map to PA 99 (Rest of PA)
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
        fixture_result = {"fixture": str(args.fixture), "checked_rating_areas": sorted(ra_map.keys())}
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
