from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from mini_app.bounds import BoundsValidationError, ExportBounds
from mini_app.permissions import MiniAppPermissions, PermissionDeniedError
from mini_app.viewer import (
    format_jsonl_audit_records,
    format_rate_filing_tables,
    format_rate_filing_tables_from_text,
    list_artifacts,
    preview_artifact,
    render_rate_tables_text,
    verify_artifacts,
)


def _read_path_bounded(path: Path, bounds: ExportBounds) -> str:
    """Reads a user-supplied path (positional CLI form) with the same bounds.

    Symlinks are followed here: the user named this path explicitly. The
    export-dir-relative path (resolve_within_root) keeps the stricter guard.
    """
    if not path.is_file():
        raise BoundsValidationError(f"Artifact not found: {path}")
    size = path.stat().st_size
    if size > bounds.max_file_bytes:
        raise BoundsValidationError(
            f"File size {size} exceeds max_file_bytes={bounds.max_file_bytes}: {path.name}"
        )
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BoundsValidationError(f"Artifact {path} is not valid UTF-8.") from exc


def _write_text_atomic(path: Path, content: str) -> None:
    """Writes to a temp file in the target directory, then atomically replaces.

    A failed write never truncates an existing file and never leaves a partial
    file at the target path.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.parent / f".{path.name}.{os.getpid()}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise


def main(
    argv: list[str] | None = None,
    *,
    bounds: ExportBounds | None = None,
    permissions: MiniAppPermissions | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="keystone-export-viewer")
    parser.add_argument("--export-dir", type=Path, default=Path("."))
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--max-artifacts", type=int, default=256)
    parser.add_argument("--max-file-bytes", type=int, default=2 * 1024 * 1024)
    parser.add_argument("--max-preview-lines", type=int, default=50)
    parser.add_argument("--max-line-chars", type=int, default=512)
    parser.add_argument("--max-path-depth", type=int, default=6)
    parser.add_argument("--allow-network", action="store_true")

    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("verify")

    p_inspect = sub.add_parser("inspect")
    p_inspect.add_argument("--file", required=True, dest="rel_file")
    p_preview = sub.add_parser("preview")
    p_preview.add_argument("--file", required=True, dest="rel_file")

    p_audit = sub.add_parser("format-audit")
    p_audit.add_argument("--file", required=True, dest="rel_file")

    p_rates = sub.add_parser("format-rates")
    p_rates.add_argument("file_pos", nargs="?", default=None, help="HTML file, or - for stdin (default)")
    p_rates.add_argument("--file", required=False, dest="rel_file", default=None)
    p_rates.add_argument("--output", default=None, help="write formatted output to this file")
    p_rates.add_argument("--max-lines", type=int, default=50)

    args = parser.parse_args(argv)
    if bounds is None:
        bounds = ExportBounds(
            max_artifacts=args.max_artifacts,
            max_file_bytes=args.max_file_bytes,
            max_preview_lines=args.max_preview_lines,
            max_line_chars=args.max_line_chars,
            max_path_depth=args.max_path_depth,
        )
    perms = permissions if permissions is not None else MiniAppPermissions(
        local_read=True, network_access=bool(args.allow_network)
    )

    try:
        if args.command == "list":
            items = list_artifacts(args.export_dir, bounds=bounds, permissions=perms)
            for item in items:
                print(f"{item.rel_path}\t{item.size_bytes}")
            return 0

        if args.command == "verify":
            manifest = args.manifest or (args.export_dir / "MANIFEST.sha256")
            # A missing manifest is a usage error, not a bounds violation:
            # fail with exit 1 and a clear message instead of a BOUNDS_ERROR.
            if not manifest.is_file():
                print(f"MANIFEST_NOT_FOUND: {manifest}", file=sys.stderr)
                return 1
            results = verify_artifacts(args.export_dir, manifest, bounds=bounds, permissions=perms)
            has_issue = False
            for r in results:
                print(f"{r.status}\t{r.rel_path}")
                if r.status != "MATCH":
                    has_issue = True
            return 2 if has_issue else 0

        if args.command in ("inspect", "preview"):
            lines = preview_artifact(args.export_dir, args.rel_file, bounds=bounds, permissions=perms)
            for line in lines:
                print(line)
            return 0

        if args.command == "format-audit":
            records = format_jsonl_audit_records(
                args.export_dir,
                args.rel_file,
                bounds=bounds,
                permissions=perms,
            )
            for rec in records:
                print(rec.summary)
            return 0

        if args.command == "format-rates":
            source = args.rel_file or args.file_pos or "-"
            if source == "-":
                text = sys.stdin.read()
                if len(text.encode("utf-8")) > bounds.max_file_bytes:
                    raise BoundsValidationError(
                        f"stdin size exceeds max_file_bytes={bounds.max_file_bytes}"
                    )
                tables = format_rate_filing_tables_from_text(text, bounds=bounds)
            elif args.rel_file is not None:
                tables = format_rate_filing_tables(
                    args.export_dir,
                    args.rel_file,
                    bounds=bounds,
                    permissions=perms,
                )
            else:
                text = _read_path_bounded(Path(source), bounds)
                tables = format_rate_filing_tables_from_text(text, bounds=bounds)

            lines = render_rate_tables_text(tables, max_lines=args.max_lines)
            if args.output is not None:
                raw_output = args.output
                if raw_output.endswith(("/", "\\")):
                    raise BoundsValidationError(
                        f"output path must not end with a separator: {raw_output}"
                    )
                out_path = Path(raw_output)
                if out_path.is_symlink():
                    out_path = out_path.resolve()
                try:
                    _write_text_atomic(out_path, "\n".join(lines) + ("\n" if lines else ""))
                except OSError as exc:
                    print(f"OUTPUT_ERROR: {exc}", file=sys.stderr)
                    return 1
            else:
                for line in lines:
                    print(line)
            return 0

    except PermissionDeniedError as exc:
        print(f"PERMISSION_DENIED: {exc}", file=sys.stderr)
        return 3
    except BoundsValidationError as exc:
        print(f"BOUNDS_ERROR: {exc}", file=sys.stderr)
        return 3

    return 1


if __name__ == "__main__":
    sys.exit(main())
