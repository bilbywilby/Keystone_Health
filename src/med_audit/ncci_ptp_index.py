"""Zero-dependency CMS NCCI PTP ZIP ingestion and effective-date index."""
from __future__ import annotations

import csv
import io
import json
import sqlite3
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class PtpEdit:
    setting: str          # "practitioner" | "hospital"
    col1: str             # Comprehensive CPT/HCPCS code
    col2: str             # Component CPT/HCPCS code
    effective_date: str   # YYYYMMDD
    deletion_date: str    # YYYYMMDD or "99991231"
    modifier_ind: str     # "0" (not allowed), "1" (allowed), "9" (N/A)
    version: str          # e.g. "v330r0"


def _normalize_date(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) == 8:
        return digits
    if not digits or raw.strip() == "*" or raw.strip().upper().startswith("STAR"):
        return "99991231"
    raise ValueError(f"Unrecognized NCCI date: {raw!r}")


def parse_ptp_rows(rows: Iterable[list[str]], setting: str, version: str) -> list[PtpEdit]:
    edits: list[PtpEdit] = []
    for row in rows:
        if len(row) < 6:
            continue
        col1 = row[0].strip().upper()
        col2 = row[1].strip().upper()
        if not col1 or not col2 or col1 in {"COL1", "COLUMN1", "COLUMN 1"}:
            continue
        eff = _normalize_date(row[2].strip())
        dele = _normalize_date(row[3].strip())
        mod_ind = row[5].strip()
        edits.append(
            PtpEdit(
                setting=setting,
                col1=col1,
                col2=col2,
                effective_date=eff,
                deletion_date=dele,
                modifier_ind=mod_ind,
                version=version,
            )
        )
    return edits


def ingest_ncci_zip(zip_path: Path, db_path: Path, setting: str, version: str) -> int:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ncci_ptp (
                setting TEXT NOT NULL,
                col1 TEXT NOT NULL,
                col2 TEXT NOT NULL,
                effective_date TEXT NOT NULL,
                deletion_date TEXT NOT NULL,
                modifier_ind TEXT NOT NULL,
                version TEXT NOT NULL,
                PRIMARY KEY (setting, col1, col2, effective_date, version)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ncci_pair ON ncci_ptp (setting, col1, col2)")
        total = 0
        with zipfile.ZipFile(zip_path, "r") as zf:
            for name in sorted(zf.namelist()):
                lower = name.lower()
                if not (lower.endswith(".txt") or lower.endswith(".csv")):
                    continue
                raw = zf.read(name).decode("utf-8", errors="replace")
                first = raw.splitlines()[0] if raw.splitlines() else ""
                delim = "\t" if "\t" in first else ","
                reader = csv.reader(io.StringIO(raw), delimiter=delim)
                edits = parse_ptp_rows(reader, setting=setting, version=version)
                if not edits:
                    continue
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO ncci_ptp
                    (setting, col1, col2, effective_date, deletion_date, modifier_ind, version)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [(e.setting, e.col1, e.col2, e.effective_date, e.deletion_date, e.modifier_ind, e.version) for e in edits],
                )
                total += len(edits)
        conn.commit()
        return total
    finally:
        conn.close()


def check_pair(
    db_path: Path,
    code_a: str,
    code_b: str,
    dos_yyyymmdd: str,
    setting: str = "practitioner",
    modifiers: Iterable[str] = (),
) -> dict[str, object]:
    a, b = code_a.strip().upper(), code_b.strip().upper()
    mod_set = {m.strip().upper() for m in modifiers}
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            """
            SELECT col1, col2, effective_date, deletion_date, modifier_ind, version
            FROM ncci_ptp
            WHERE setting = ?
              AND ((col1 = ? AND col2 = ?) OR (col1 = ? AND col2 = ?))
              AND effective_date <= ?
              AND deletion_date >= ?
            ORDER BY version DESC
            """,
            (setting, a, b, b, a, dos_yyyymmdd, dos_yyyymmdd),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return {"bundled": False, "matches": []}

    matches = []
    for col1, col2, eff, dele, mod_ind, version in rows:
        bypassed = mod_ind == "1" and bool(mod_set & {"59", "XE", "XS", "XP", "XU"})
        matches.append(
            {
                "col1": col1,
                "col2": col2,
                "effective_date": eff,
                "deletion_date": dele,
                "modifier_ind": mod_ind,
                "version": version,
                "modifier_bypassed": bypassed,
            }
        )
    return {"bundled": True, "matches": matches}


def main_json(payload: dict[str, object]) -> str:
    return json.dumps(payload, sort_keys=True)
