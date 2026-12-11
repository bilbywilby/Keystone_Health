#!/usr/bin/env python3
"""Atomic claims registry exporter with RFC 8785 canonicalization and SHA-256 chaining.

Supports:
- Export Target A: ``claims_registry.csv`` and ``claims_registry.xlsx``
  (uses OpenPyXL when installed, with a stdlib OOXML ``.xlsx`` fallback).
- Export Target B: RFC 8785 canonical JSON records with linear SHA-256
  hash chaining (``e_i.prev_hash = H(e_{i-1})``) and ``MANIFEST.sha256``.

All writes stage through a restricted scratch path (``umask 077`` / ``0o600``)
and commit via same-filesystem ``tempfile.mkstemp`` + ``os.replace``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import tempfile
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from src.or_engine import (
    AuditReport,
    ClaimsRegistrySchema,
    OrEngine,
    schema_to_json_dict,
)
from src.schema import ClaimRecord, PiiSanitizer

try:  # Optional OpenPyXL support; stdlib OOXML writer used when absent.
    import openpyxl

    HAS_OPENPYXL = True
except ImportError:  # pragma: no cover - exercised when openpyxl is absent
    HAS_OPENPYXL = False

GENESIS_HASH = "0" * 64

REGISTRY_COLUMNS: tuple[str, ...] = (
    "claim_id",
    "patient_pseudonym",
    "facility_name",
    "collector_track",
    "template_code",
    "submission_date",
    "status",
    "certified_mail_no",
    "response_deadline",
    "billed_amount",
    "allowed_amount",
    "primary_finding_rule",
    "content_url",
)


def save_atomic_export(scratch_path: str | Path, final_path: str | Path) -> None:
    """Perform an atomic POSIX file write bounded by umask 077 and mode 0600."""
    scratch_str = str(scratch_path)
    final_str = str(final_path)
    old_mask = os.umask(0o077)
    temp_path: str | None = None
    try:
        dest_dir = os.path.dirname(os.path.abspath(final_str))
        os.makedirs(dest_dir, mode=0o700, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(dir=dest_dir, prefix=".tmp_export_")
        with os.fdopen(fd, "wb") as dst, open(scratch_str, "rb") as src:
            shutil.copyfileobj(src, dst)
            dst.flush()
            os.fsync(dst.fileno())
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, final_str)
        temp_path = None
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass
        os.umask(old_mask)


def write_atomic_bytes(
    data: bytes, final_path: Path, scratch_dir: Path
) -> None:
    """Write bytes to scratch_dir then atomically replace final_path."""
    old_mask = os.umask(0o077)
    scratch_file: Path | None = None
    try:
        scratch_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(scratch_dir, 0o700)
        fd, tmp_name = tempfile.mkstemp(dir=scratch_dir, prefix=".stage_")
        scratch_file = Path(tmp_name)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(scratch_file, 0o600)
        save_atomic_export(scratch_file, final_path)
    finally:
        if scratch_file is not None and scratch_file.exists():
            try:
                scratch_file.unlink()
            except OSError:
                pass
        os.umask(old_mask)


def _jcs_normalize(value: Any) -> Any:
    """Normalize Python values for RFC 8785 (JCS) deterministic serialization."""
    if value is None or isinstance(value, (bool, str, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("RFC 8785 JSON does not permit NaN or Infinity")
        if value == 0.0:
            return 0
        if value.is_integer():
            return int(value)
        return value
    if isinstance(value, Mapping):
        return {str(k): _jcs_normalize(v) for k, v in sorted(value.items(), key=lambda item: str(item[0]))}
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        return [_jcs_normalize(item) for item in value]
    raise TypeError(f"Unsupported type for RFC 8785 JSON serialization: {type(value).__name__}")


def canonicalize_json_bytes(obj: Any) -> bytes:
    """Serialize obj according to RFC 8785 compact sorted-key UTF-8 JSON."""
    normalized = _jcs_normalize(obj)
    text = json.dumps(
        normalized,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return text.encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _col_letter(index_zero_based: int) -> str:
    result = ""
    n = index_zero_based + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result


def _write_xlsx_stdlib(
    rows: list[list[Any]], scratch_xlsx: Path
) -> None:
    """Write a minimal valid OOXML .xlsx workbook using Python stdlib only."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="ClaimsRegistry" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )

    row_xml_parts: list[str] = []
    for r_idx, row in enumerate(rows, start=1):
        cells: list[str] = []
        for c_idx, val in enumerate(row):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                text = xml_escape("" if val is None else str(val))
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>')
        row_xml_parts.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
        "</worksheet>"
    )

    with zipfile.ZipFile(scratch_xlsx, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def _export_xlsx(
    records: Sequence[ClaimsRegistrySchema],
    final_path: Path,
    scratch_dir: Path,
) -> None:
    scratch_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(scratch_dir, 0o700)
    fd, tmp_name = tempfile.mkstemp(dir=scratch_dir, prefix=".xlsx_", suffix=".xlsx")
    os.close(fd)
    scratch_xlsx = Path(tmp_name)
    try:
        rows: list[list[Any]] = [list(REGISTRY_COLUMNS)]
        for rec in records:
            d = schema_to_json_dict(rec)
            rows.append([d[col] for col in REGISTRY_COLUMNS])

        if HAS_OPENPYXL:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "ClaimsRegistry"
            for row in rows:
                ws.append(row)
            wb.save(scratch_xlsx)
        else:
            _write_xlsx_stdlib(rows, scratch_xlsx)
        os.chmod(scratch_xlsx, 0o600)
        save_atomic_export(scratch_xlsx, final_path)
    finally:
        if scratch_xlsx.exists():
            try:
                scratch_xlsx.unlink()
            except OSError:
                pass


def _export_csv(
    records: Sequence[ClaimsRegistrySchema],
    final_path: Path,
    scratch_dir: Path,
) -> None:
    scratch_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(scratch_dir, 0o700)
    fd, tmp_name = tempfile.mkstemp(dir=scratch_dir, prefix=".csv_", suffix=".csv")
    scratch_csv = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(REGISTRY_COLUMNS))
            writer.writeheader()
            for rec in records:
                d = schema_to_json_dict(rec)
                writer.writerow({col: d[col] for col in REGISTRY_COLUMNS})
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(scratch_csv, 0o600)
        save_atomic_export(scratch_csv, final_path)
    finally:
        if scratch_csv.exists():
            try:
                scratch_csv.unlink()
            except OSError:
                pass


@dataclass(frozen=True, slots=True)
class ExportManifestEntry:
    filename: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class ExportBatchResult:
    export_dir: Path
    manifest_path: Path
    entries: tuple[ExportManifestEntry, ...]
    json_chain_files: tuple[Path, ...]
    csv_path: Path
    xlsx_path: Path


def export_bundle(
    audited_items: Sequence[tuple[ClaimRecord, AuditReport, ClaimsRegistrySchema]],
    export_dir: Path,
    scratch_dir: Path,
) -> ExportBatchResult:
    """Export canonical hash-chained JSON records, CSV, XLSX, and MANIFEST.sha256."""
    export_dir.mkdir(parents=True, exist_ok=True)
    scratch_dir.mkdir(parents=True, exist_ok=True)

    sorted_items = sorted(audited_items, key=lambda item: item[0].claim_id)
    entries: list[ExportManifestEntry] = []
    chain_files: list[Path] = []
    registry_records: list[ClaimsRegistrySchema] = []

    prev_hash = GENESIS_HASH
    for idx, (claim, report, registry) in enumerate(sorted_items):
        filename = f"{claim.claim_id}_export.json"
        dest_path = export_dir / filename
        updated_registry = ClaimsRegistrySchema(
            **{
                **schema_to_json_dict(registry),
                "content_url": str(dest_path),
            }
        )
        registry_records.append(updated_registry)

        payload = {
            "schema_version": "1.0",
            "chain_index": idx,
            "prev_hash": prev_hash,
            "claim_id": claim.claim_id,
            "subject_join_key": claim.subject.join_key,
            "audit": report.to_dict(),
            "registry": schema_to_json_dict(updated_registry),
        }
        raw_bytes = canonicalize_json_bytes(payload)
        write_atomic_bytes(raw_bytes, dest_path, scratch_dir)
        digest = sha256_bytes(raw_bytes)
        entries.append(
            ExportManifestEntry(
                filename=filename,
                sha256=digest,
                size_bytes=len(raw_bytes),
            )
        )
        chain_files.append(dest_path)
        prev_hash = digest

    csv_path = export_dir / "claims_registry.csv"
    _export_csv(registry_records, csv_path, scratch_dir)
    csv_bytes = csv_path.read_bytes()
    entries.append(
        ExportManifestEntry(
            filename=csv_path.name,
            sha256=sha256_bytes(csv_bytes),
            size_bytes=len(csv_bytes),
        )
    )

    xlsx_path = export_dir / "claims_registry.xlsx"
    _export_xlsx(registry_records, xlsx_path, scratch_dir)
    xlsx_bytes = xlsx_path.read_bytes()
    entries.append(
        ExportManifestEntry(
            filename=xlsx_path.name,
            sha256=sha256_bytes(xlsx_bytes),
            size_bytes=len(xlsx_bytes),
        )
    )

    manifest_lines = [
        f"{entry.filename}  {entry.sha256}  {entry.size_bytes}"
        for entry in entries
    ]
    manifest_bytes = ("\n".join(manifest_lines) + "\n").encode("utf-8")
    manifest_path = export_dir / "MANIFEST.sha256"
    write_atomic_bytes(manifest_bytes, manifest_path, scratch_dir)

    return ExportBatchResult(
        export_dir=export_dir,
        manifest_path=manifest_path,
        entries=tuple(entries),
        json_chain_files=tuple(chain_files),
        csv_path=csv_path,
        xlsx_path=xlsx_path,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.claims_registry_exporter",
        description="Export audited claims into RFC 8785 JSON chain, CSV, XLSX, and MANIFEST.sha256.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        nargs="+",
        required=True,
        help="Input claim JSON file(s).",
    )
    parser.add_argument(
        "--export-dir",
        type=Path,
        default=Path("data/export"),
        help="Zone 4 export directory.",
    )
    parser.add_argument(
        "--scratch-dir",
        type=Path,
        default=Path("data/scratch"),
        help="Restricted scratch staging directory.",
    )
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=None,
        help="Override audit evaluation date (YYYY-MM-DD).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    sanitizer: PiiSanitizer | None = None
    try:
        sanitizer = PiiSanitizer.from_env()
    except Exception:
        sanitizer = None

    engine = OrEngine()
    items: list[tuple[ClaimRecord, AuditReport, ClaimsRegistrySchema]] = []
    for path in args.input:
        payload = json.loads(path.read_text(encoding="utf-8"))
        claim = ClaimRecord.from_dict(payload, sanitizer)
        report = engine.audit_claim(claim, as_of_date=args.as_of)
        registry = engine.map_claim(claim, report)
        items.append((claim, report, registry))

    result = export_bundle(items, args.export_dir, args.scratch_dir)
    print(
        f"Exported {len(items)} claim(s) | "
        f"xlsx_engine={'openpyxl' if HAS_OPENPYXL else 'stdlib_ooxml'} | "
        f"manifest={result.manifest_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
