from __future__ import annotations

import json
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from mini_app.bounds import BoundsValidationError, ExportBounds, resolve_within_root
from mini_app.manifest_verifier import (
    ArtifactVerification,
    collect_disk_artifacts,
    verify_export_manifest,
)
from mini_app.permissions import MiniAppPermissions


@dataclass(frozen=True)
class ArtifactSummary:
    rel_path: str
    size_bytes: int


@dataclass(frozen=True)
class FormattedAuditRecord:
    line_number: int
    summary: str
    fields: dict[str, str]


@dataclass(frozen=True)
class RateTableSummary:
    table_index: int
    headers: list[str]
    rows: list[list[str]]
    truncated: bool


def _sanitize_text(value: str, max_chars: int) -> str:
    cleaned = "".join(ch if (ord(ch) >= 32 and ord(ch) != 127) else "?" for ch in value)
    if len(cleaned) > max_chars:
        return cleaned[:max_chars] + "..."
    return cleaned


def _read_bounded_utf8(
    export_dir: Path,
    rel_path: str,
    bounds: ExportBounds,
    permissions: MiniAppPermissions,
) -> str:
    permissions.require_local_read()
    target = resolve_within_root(export_dir, rel_path, max_depth=bounds.max_path_depth)
    if not target.is_file():
        raise BoundsValidationError(f"Artifact not found: {rel_path}")
    size = target.stat().st_size
    if size > bounds.max_file_bytes:
        raise BoundsValidationError(
            f"Artifact {rel_path} size {size} exceeds max_file_bytes={bounds.max_file_bytes}"
        )
    try:
        return target.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BoundsValidationError(f"Artifact {rel_path} is not valid UTF-8.") from exc


def list_artifacts(
    export_dir: Path,
    bounds: ExportBounds = ExportBounds(),
    permissions: MiniAppPermissions = MiniAppPermissions(),
) -> list[ArtifactSummary]:
    permissions.require_local_read()
    rel_paths = collect_disk_artifacts(export_dir, bounds=bounds)
    summaries: list[ArtifactSummary] = []
    for rel in rel_paths:
        target = resolve_within_root(export_dir, rel, max_depth=bounds.max_path_depth)
        size = target.stat().st_size
        if size > bounds.max_file_bytes:
            raise BoundsValidationError(
                f"Artifact {rel} size {size} exceeds max_file_bytes={bounds.max_file_bytes}"
            )
        summaries.append(ArtifactSummary(rel_path=rel, size_bytes=size))
    return summaries


def preview_artifact(
    export_dir: Path,
    rel_path: str,
    bounds: ExportBounds = ExportBounds(),
    permissions: MiniAppPermissions = MiniAppPermissions(),
) -> list[str]:
    text = _read_bounded_utf8(export_dir, rel_path, bounds=bounds, permissions=permissions)
    lines: list[str] = []
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        if len(lines) >= bounds.max_preview_lines:
            break
        clean = "".join(ch if (ord(ch) >= 32 and ord(ch) != 127) else "?" for ch in raw_line)
        if len(clean) > bounds.max_line_chars:
            raise BoundsValidationError(
                f"Line {line_no} in {rel_path} exceeds max_line_chars={bounds.max_line_chars}"
            )
        lines.append(clean)
    return lines


def verify_artifacts(
    export_dir: Path,
    manifest_path: Path,
    bounds: ExportBounds = ExportBounds(),
    permissions: MiniAppPermissions = MiniAppPermissions(),
) -> list[ArtifactVerification]:
    permissions.require_local_read()
    return verify_export_manifest(export_dir=export_dir, manifest_path=manifest_path, bounds=bounds)


def _scalar_to_text(value: Any, max_chars: int) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        encoded = json.dumps(value, ensure_ascii=True, separators=(",", ":"))
        return _sanitize_text(encoded, max_chars=max_chars)
    return _sanitize_text(str(value), max_chars=max_chars)


def format_jsonl_audit_records(
    export_dir: Path,
    rel_path: str,
    bounds: ExportBounds = ExportBounds(),
    permissions: MiniAppPermissions = MiniAppPermissions(),
) -> list[FormattedAuditRecord]:
    text = _read_bounded_utf8(export_dir, rel_path, bounds=bounds, permissions=permissions)
    records: list[FormattedAuditRecord] = []

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        if len(records) >= bounds.max_preview_lines:
            break
        if len(raw_line) > bounds.max_line_chars:
            raise BoundsValidationError(
                f"JSONL line {line_no} in {rel_path} exceeds max_line_chars={bounds.max_line_chars}."
            )

        try:
            # strict=False tolerates raw control characters inside strings;
            # every field is sanitized below before it is shown.
            obj = json.loads(stripped, strict=False)
        except json.JSONDecodeError as exc:
            raise BoundsValidationError(
                f"Malformed JSONL record on line {line_no} in {rel_path}."
            ) from exc

        if not isinstance(obj, dict):
            raise BoundsValidationError(
                f"JSONL record on line {line_no} in {rel_path} must be a JSON object."
            )

        sorted_keys = sorted(str(k) for k in obj.keys())[:16]
        fields: dict[str, str] = {}
        parts: list[str] = []
        for key in sorted_keys:
            raw = obj[key]
            if isinstance(raw, (dict, list)):
                raise BoundsValidationError(
                    f"Field '{key}' on line {line_no} in {rel_path} must be a scalar value."
                )
            clean_key = _sanitize_text(key, max_chars=64)
            clean_val = _scalar_to_text(raw, max_chars=bounds.max_line_chars)
            fields[clean_key] = clean_val
            parts.append(f"{clean_key}={clean_val}")

        summary = f"#{line_no}: " + (" | ".join(parts) if parts else "(empty)")
        records.append(
            FormattedAuditRecord(
                line_number=line_no,
                summary=_sanitize_text(summary, max_chars=bounds.max_line_chars * 2),
                fields=fields,
            )
        )

    return records


_MAX_SPAN_COLS = 32
_MAX_SPAN_ROWS = 1000


def _span_attr(attrs: list[tuple[str, str | None]], name: str, maximum: int) -> int:
    """Parses colspan/rowspan bounds-safely; rowspan=0 means 'to the end of the table'."""
    for key, value in attrs:
        if key.lower() != name:
            continue
        try:
            parsed = int(str(value).strip())
        except (TypeError, ValueError):
            return 1
        if name == "rowspan" and parsed == 0:
            return 0
        return max(1, min(parsed, maximum))
    return 1


class _RateTableParser(HTMLParser):
    def __init__(self, max_tables: int, max_rows: int, max_cols: int, max_cell_chars: int) -> None:
        super().__init__(convert_charrefs=True)
        self.max_tables = max_tables
        self.max_rows = max_rows
        self.max_cols = max_cols
        self.max_cell_chars = max_cell_chars
        self.tables: list[RateTableSummary] = []
        self.truncated = False

        self._table_depth = 0
        self._in_row = False
        self._cell_kind: str | None = None
        self._cell_chunks: list[str] = []
        self._cell_colspan = 1
        self._cell_rowspan = 1
        self._cur_headers: list[str] = []
        self._cur_rows: list[list[str]] = []
        self._cur_row_cells: list[tuple[int, str]] = []
        self._cur_row_has_th = False
        self._active_table_idx = 0

        # Rowspan grid: spans from earlier rows carry into later rows of the table.
        self._active_rowspans: list[dict] = []
        self._row_active_entries: list[dict] = []
        self._row_active_ids: set[int] = set()
        self._row_active_cells: list[tuple[int, str]] = []
        self._row_occupied: set[int] = set()

    def _begin_row(self) -> None:
        self._in_row = True
        self._cur_row_cells = []
        self._cur_row_has_th = False
        self._row_occupied = set()
        self._row_active_cells = []
        self._row_active_entries = list(self._active_rowspans)
        self._row_active_ids = {id(entry) for entry in self._row_active_entries}
        for entry in self._row_active_entries:
            for col in range(entry["column"], entry["column"] + entry["colspan"]):
                self._row_occupied.add(col)
            self._row_active_cells.append((entry["column"], entry["text"]))

    def _next_free_column(self) -> int:
        col = 0
        while col in self._row_occupied:
            col += 1
        return col

    def _commit_cell(self) -> None:
        if self._cell_kind is None:
            return
        raw_cell = " ".join("".join(self._cell_chunks).split())
        cell = _sanitize_text(raw_cell, max_chars=self.max_cell_chars)
        column = self._next_free_column()
        colspan = self._cell_colspan
        rowspan = self._cell_rowspan
        if column + colspan > self.max_cols:
            self.truncated = True
        else:
            self._cur_row_cells.append((column, cell))
            for col in range(column, column + colspan):
                self._row_occupied.add(col)
            if rowspan != 1:
                self._active_rowspans.append(
                    {
                        "column": column,
                        "colspan": colspan,
                        "remaining": -1 if rowspan == 0 else rowspan - 1,
                        "text": cell,
                    }
                )
        if self._cell_kind == "th":
            self._cur_row_has_th = True
        self._cell_kind = None
        self._cell_chunks = []
        self._cell_colspan = 1
        self._cell_rowspan = 1

    def _commit_row(self) -> None:
        if not self._in_row:
            return
        self._commit_cell()
        merged = sorted(self._row_active_cells + self._cur_row_cells, key=lambda pair: pair[0])
        texts = [text for _, text in merged]
        if any(text for text in texts):
            # Rows whose cells are all blank are skipped so they never consume
            # the --max-lines budget.
            if self._cur_row_has_th and not self._cur_headers:
                self._cur_headers = texts
            else:
                self._cur_rows.append(texts)

        # Advance only spans that were already active when this row began;
        # spans created in this row start spanning from the next row.
        still_active: list[dict] = []
        for entry in self._active_rowspans:
            if id(entry) in self._row_active_ids and entry["remaining"] != -1:
                entry["remaining"] -= 1
            if entry["remaining"] != 0:
                still_active.append(entry)
        self._active_rowspans = still_active

        self._in_row = False
        self._cur_row_cells = []
        self._cur_row_has_th = False
        self._row_active_cells = []
        self._row_active_entries = []
        self._row_active_ids = set()

    def _finish_table(self) -> None:
        if self._table_depth > 0:
            return
        self._commit_row()
        if len(self.tables) < self.max_tables:
            self.tables.append(
                RateTableSummary(
                    table_index=self._active_table_idx,
                    headers=self._cur_headers,
                    rows=self._cur_rows,
                    truncated=self.truncated,
                )
            )
        self._cur_headers = []
        self._cur_rows = []
        self._active_rowspans = []
        self._row_occupied = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "table":
            if self._table_depth == 0:
                if len(self.tables) >= self.max_tables:
                    self.truncated = True
                self._active_table_idx = len(self.tables)
                self._cur_headers = []
                self._cur_rows = []
                self._active_rowspans = []
            self._table_depth += 1
            return

        if self._table_depth != 1 or len(self.tables) >= self.max_tables:
            return

        if t == "tr":
            self._commit_row()
            if len(self._cur_rows) >= self.max_rows:
                self.truncated = True
                return
            self._begin_row()
        elif t in ("th", "td") and self._in_row:
            self._commit_cell()
            if len(self._row_occupied) >= self.max_cols:
                self.truncated = True
                return
            self._cell_kind = t
            self._cell_chunks = []
            self._cell_colspan = _span_attr(attrs, "colspan", _MAX_SPAN_COLS)
            self._cell_rowspan = _span_attr(attrs, "rowspan", _MAX_SPAN_ROWS)

    def handle_data(self, data: str) -> None:
        # Data is collected into the current cell even from nested tables
        # inside it: inner tags never touch the outer cell state, so the cell
        # text stays complete instead of being silently dropped.
        if self._in_row and self._cell_kind is not None:
            self._cell_chunks.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("th", "td") and self._table_depth == 1 and self._in_row:
            self._commit_cell()
        elif t == "tr" and self._table_depth == 1:
            self._commit_row()
        elif t == "table" and self._table_depth > 0:
            self._table_depth -= 1
            self._finish_table()

    def finalize(self) -> None:
        """Flush a table left open by unclosed tags at end of input."""
        if self._table_depth > 0:
            self._table_depth = 0
            self._finish_table()


def format_rate_filing_tables_from_text(
    text: str,
    bounds: ExportBounds = ExportBounds(),
) -> list[RateTableSummary]:
    max_tables = min(bounds.max_artifacts, 64)
    parser = _RateTableParser(
        max_tables=max_tables,
        max_rows=bounds.max_preview_lines,
        max_cols=24,
        max_cell_chars=bounds.max_line_chars,
    )
    parser.feed(text)
    parser.close()
    parser.finalize()
    return parser.tables


def format_rate_filing_tables(
    export_dir: Path,
    rel_path: str,
    bounds: ExportBounds = ExportBounds(),
    permissions: MiniAppPermissions = MiniAppPermissions(),
) -> list[RateTableSummary]:
    text = _read_bounded_utf8(export_dir, rel_path, bounds=bounds, permissions=permissions)
    return format_rate_filing_tables_from_text(text, bounds=bounds)


def render_rate_tables_text(tables: list[RateTableSummary], max_lines: int = 50) -> list[str]:
    lines: list[str] = []
    for tbl in tables:
        if len(lines) >= max_lines:
            break
        header_line = " | ".join(tbl.headers) if tbl.headers else ""
        lines.append(f"[Table {tbl.table_index}]" + (f" {header_line}" if header_line else ""))
        for row in tbl.rows:
            if len(lines) >= max_lines:
                break
            lines.append("  " + " | ".join(row))
        if tbl.truncated and len(lines) < max_lines:
            lines.append(f"  (table {tbl.table_index} truncated by bounds)")
    return lines
