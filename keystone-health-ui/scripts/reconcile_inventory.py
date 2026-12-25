#!/usr/bin/env python3
"""Compare two repository trees for reconciliation (stdlib only).

Reports, per relative path: files only on one side, files whose contents
differ (SHA-256), and for Python files the top-level definitions on each side.

Usage:
  reconcile_inventory.py --left <dir> --right <dir> [--json] [--max-file-bytes N]
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import sys
from pathlib import Path

EXCLUDE_DIRS = {".git", "__pycache__", ".gradle", "build", "node_modules", ".pytest_cache"}
MAX_FILE_BYTES = 4 * 1024 * 1024


def iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in EXCLUDE_DIRS for part in path.relative_to(root).parts):
            continue
        yield path


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def py_symbols(path: Path) -> list[str]:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return ["<file too large>"]
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError, OSError) as exc:
        return [f"<unparseable: {type(exc).__name__}>"]
    names = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.append(f"def {node.name}")
        elif isinstance(node, ast.ClassDef):
            names.append(f"class {node.name}")
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    names.append(f"var {target.id}")
    return names


def inventory(root: Path) -> dict[str, dict]:
    out = {}
    for path in iter_files(root):
        rel = path.relative_to(root).as_posix()
        entry = {"sha256": digest(path), "size": path.stat().st_size}
        if path.suffix == ".py":
            entry["symbols"] = py_symbols(path)
        out[rel] = entry
    return out


def compare(left: Path, right: Path) -> dict:
    inv_left = inventory(left)
    inv_right = inventory(right)
    only_left = sorted(set(inv_left) - set(inv_right))
    only_right = sorted(set(inv_right) - set(inv_left))
    differing = []
    symbol_diffs = []
    for rel in sorted(set(inv_left) & set(inv_right)):
        if inv_left[rel]["sha256"] != inv_right[rel]["sha256"]:
            differing.append(rel)
        left_syms = set(inv_left[rel].get("symbols", []))
        right_syms = set(inv_right[rel].get("symbols", []))
        if left_syms != right_syms:
            symbol_diffs.append(
                {
                    "path": rel,
                    "only_left": sorted(left_syms - right_syms),
                    "only_right": sorted(right_syms - left_syms),
                }
            )
    return {
        "left": str(left),
        "right": str(right),
        "files_left": len(inv_left),
        "files_right": len(inv_right),
        "only_left": only_left,
        "only_right": only_right,
        "differing": differing,
        "symbol_diffs": symbol_diffs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reconcile_inventory")
    parser.add_argument("--left", required=True, type=Path)
    parser.add_argument("--right", required=True, type=Path)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    for side in (args.left, args.right):
        if side.is_symlink() or not side.is_dir():
            print(f"ERROR: not a plain directory: {side}", file=sys.stderr)
            return 1

    report = compare(args.left, args.right)
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"left:  {report['left']} ({report['files_left']} files)")
        print(f"right: {report['right']} ({report['files_right']} files)")
        print(f"only in left:  {report['only_left'] or 'none'}")
        print(f"only in right: {report['only_right'] or 'none'}")
        print(f"content differs: {report['differing'] or 'none'}")
        for diff in report["symbol_diffs"]:
            print(f"symbols {diff['path']}: -left {diff['only_left']} +right {diff['only_right']}")

    identical = not (report["only_left"] or report["only_right"] or report["differing"] or report["symbol_diffs"])
    return 0 if identical else 2


if __name__ == "__main__":
    sys.exit(main())
