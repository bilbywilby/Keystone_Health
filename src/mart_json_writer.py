#!/usr/bin/env python3
"""Atomic JSON writer for LedgerMartSummary snapshots.

Consumers of the public mart never see a partial file: the summary is
serialized to a sibling temporary file, flushed, ``fsync``-ed, restricted to
0600, and swapped into place with :func:`os.replace`; the parent directory
(0700) is then fsync-ed where supported.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import json
import os
import stat
import tempfile
from collections.abc import Iterable
from pathlib import Path

from src.ledger_aggregator import (
    LedgerMartSummary,
    aggregate_ledger_entries,
    aggregate_ledger_file,
)
from src.ledger_reader import LedgerEntry


def _enforce_dir_mode_0700(directory: Path) -> None:
    """Create directory if needed and enforce 0700 permissions on POSIX systems."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix":
        os.chmod(directory, stat.S_IRWXU)


def _enforce_file_mode_0600(path: Path, fd: int | None = None) -> None:
    """Enforce 0600 permissions on an open file descriptor and/or file path."""
    mode = stat.S_IRUSR | stat.S_IWUSR
    if os.name == "posix":
        if fd is not None:
            os.fchmod(fd, mode)
        os.chmod(path, mode)


def _fsync_parent_directory(directory: Path) -> None:
    """Best-effort fsync on the parent directory so the rename is durable."""
    if os.name != "posix":
        return
    try:
        dir_fd = os.open(str(directory), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        try:
            os.close(dir_fd)
        except OSError:
            pass


def write_ledger_mart_json(
    output_path: str | Path,
    summary: LedgerMartSummary,
    *,
    indent: int | None = 2,
    sort_keys: bool = False,
) -> Path:
    """Atomically write a LedgerMartSummary as JSON with 0700/0600 modes."""
    if not isinstance(summary, LedgerMartSummary):
        raise TypeError(
            f"Expected LedgerMartSummary instance, got {type(summary).__name__}."
        )

    target = Path(output_path)
    if str(target) in ("", ".") or target.is_dir():
        raise ValueError(
            f"Output path must be a file path, not a directory: {target}"
        )

    parent = target.parent if str(target.parent) else Path(".")
    _enforce_dir_mode_0700(parent)

    serialized = (
        json.dumps(
            summary.to_dict(),
            indent=indent,
            sort_keys=sort_keys,
            ensure_ascii=False,
        )
        + "\n"
    )
    encoded = serialized.encode("utf-8")

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(parent),
    )
    tmp_path = Path(tmp_name)
    closed = False

    try:
        _enforce_file_mode_0600(tmp_path, fd=fd)
        view = memoryview(encoded)
        total_written = 0
        while total_written < len(encoded):
            written = os.write(fd, view[total_written:])
            if written <= 0:
                raise OSError("Short write while writing temporary mart JSON file.")
            total_written += written
        os.fsync(fd)
        os.close(fd)
        closed = True

        os.replace(tmp_path, target)
        _enforce_file_mode_0600(target, fd=None)
        _fsync_parent_directory(parent)
    except Exception:
        if not closed:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    return target


def aggregate_entries_and_write_mart_json(
    output_path: str | Path,
    entries: Iterable[LedgerEntry],
    *,
    indent: int | None = 2,
    sort_keys: bool = False,
) -> tuple[LedgerMartSummary, Path]:
    """Aggregate an iterable of LedgerEntry items and atomically write JSON."""
    summary = aggregate_ledger_entries(entries)
    written_path = write_ledger_mart_json(
        output_path,
        summary,
        indent=indent,
        sort_keys=sort_keys,
    )
    return summary, written_path


def aggregate_file_and_write_mart_json(
    ledger_path: str | Path,
    output_path: str | Path,
    *,
    encoding: str = "utf-8",
    skip_blank_lines: bool = True,
    indent: int | None = 2,
    sort_keys: bool = False,
) -> tuple[LedgerMartSummary, Path]:
    """Stream a JSONL ledger file, compute its summary, and write JSON atomically."""
    summary = aggregate_ledger_file(
        ledger_path,
        encoding=encoding,
        skip_blank_lines=skip_blank_lines,
    )
    written_path = write_ledger_mart_json(
        output_path,
        summary,
        indent=indent,
        sort_keys=sort_keys,
    )
    return summary, written_path
