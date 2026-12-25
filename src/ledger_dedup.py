from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
from typing import Any, Iterable, Mapping


def deduplicate_ledger_rows(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate JSONL ledger rows by (record_key, record_hash) preserving audit_run_id history."""
    deduped_by_pair: dict[tuple[str, str], dict[str, Any]] = {}
    run_history_by_pair: dict[tuple[str, str], list[str]] = {}
    ordered_pairs: list[tuple[str, str]] = []

    for row in rows:
        record_key = str(row.get("record_key", "")).strip()
        record_hash = str(row.get("record_hash", "")).strip()
        pair = (record_key, record_hash)

        if pair not in deduped_by_pair:
            ordered_pairs.append(pair)
            deduped_by_pair[pair] = dict(row)
            run_history_by_pair[pair] = []
        else:
            deduped_by_pair[pair] = dict(row)

        existing_hist = row.get("audit_run_history")
        if isinstance(existing_hist, list):
            for hist_item in existing_hist:
                hist_run = str(hist_item or "").strip()
                if hist_run and hist_run not in run_history_by_pair[pair]:
                    run_history_by_pair[pair].append(hist_run)

        run_id = str(row.get("audit_run_id", "")).strip()
        if run_id and run_id not in run_history_by_pair[pair]:
            run_history_by_pair[pair].append(run_id)

    compacted: list[dict[str, Any]] = []
    for pair in ordered_pairs:
        entry = dict(deduped_by_pair[pair])
        entry["audit_run_history"] = list(run_history_by_pair[pair])
        if entry["audit_run_history"]:
            entry["audit_run_id"] = entry["audit_run_history"][-1]
        compacted.append(entry)

    return compacted


def write_compacted_jsonl_ledger(output_path: Path, rows: Iterable[Mapping[str, Any]]) -> Path:
    """Deduplicate ledger rows and write JSONL atomically with 0600 permissions."""
    compacted = deduplicate_ledger_rows(rows)
    payload = "".join(json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n" for item in compacted)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pa_ledger_", dir=str(output_path.parent))
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, output_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise

    return output_path


def load_jsonl_rows_strict(input_path: Path) -> list[dict[str, Any]]:
    """Read JSONL rows, failing with line-number context on malformed/non-object lines."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input JSONL ledger not found: {input_path}")
    rows: list[dict[str, Any]] = []
    with input_path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSON on line {line_number} of {input_path}") from exc
            if not isinstance(parsed, dict):
                raise ValueError(f"Expected JSON object on line {line_number} of {input_path}")
            rows.append(parsed)
    return rows


def compact_jsonl_ledger(input_path: Path, output_path: Path) -> dict[str, Any]:
    """Load, dedupe, and atomically write a compacted JSONL ledger. Returns summary."""
    raw_rows = load_jsonl_rows_strict(input_path)
    compacted = deduplicate_ledger_rows(raw_rows)
    write_compacted_jsonl_ledger(output_path, compacted)
    return {
        "command": "compact",
        "input_path": str(input_path),
        "output_path": str(output_path),
        "input_rows": len(raw_rows),
        "compacted_rows": len(compacted),
        "deduplicated_rows": len(raw_rows) - len(compacted),
        "status": "ok",
    }
