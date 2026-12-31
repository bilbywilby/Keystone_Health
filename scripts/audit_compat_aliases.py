#!/usr/bin/env python3
"""Audit temporary DenialDecoder compatibility aliases.

The default is read-only.  --apply-safe replaces only unambiguous legacy
property names in DenialDecoder model/test code and writes atomically (0600).
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys
import tempfile

ALIASES = (
    "filingWindowDays",
    "evidenceChecklist",
    "isOfflineRulesetVerified",
    "bridgeReady",
    "activeTab",
)

REPLACEMENTS = {
    "filingWindowDays": "appealWindowDays",
    "activeTab": "selectedTab",
}


def is_denial_decoder_path(path: pathlib.Path) -> bool:
    text = path.as_posix()
    return ("DenialDecoder" in path.name or
            "/denial/" in text or
            "DenialCodeRecord" in text)


def scan_tree(root: pathlib.Path) -> list[tuple[pathlib.Path, int, str, str]]:
    findings: list[tuple[pathlib.Path, int, str, str]] = []
    pattern = re.compile(r"\b(" + "|".join(re.escape(alias) for alias in ALIASES) + r")\b")
    for path in sorted(root.rglob("*.kt")):
        if "/build/" in path.as_posix() or not is_denial_decoder_path(path):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line_number, line in enumerate(lines, start=1):
            for match in pattern.finditer(line):
                findings.append((path, line_number, match.group(1), line.strip()))
    return findings


def atomic_write(path: pathlib.Path, content: str) -> None:
    fd, tmp_name = tempfile.mkstemp(prefix=".alias_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="keystone-health-ui", help="Source root to scan")
    parser.add_argument("--apply-safe", action="store_true", help="Replace filingWindowDays and activeTab aliases atomically")
    args = parser.parse_args()

    root = pathlib.Path(args.root)
    if not root.exists():
        print(f"Missing root: {root}", file=sys.stderr)
        return 2

    findings = scan_tree(root)
    for path, line_number, alias, snippet in findings:
        print(f"{path}:{line_number}: {alias} -> {snippet}")
    print(f"Total alias references: {len(findings)}")

    if args.apply_safe:
        by_file: dict[pathlib.Path, str] = {}
        for path, _, _, _ in findings:
            if path not in by_file:
                by_file[path] = path.read_text(encoding="utf-8")
        for path, text in by_file.items():
            updated = text
            for old, new in REPLACEMENTS.items():
                updated = re.sub(rf"\b{re.escape(old)}\b", new, updated)
            if updated != text:
                atomic_write(path, updated)
                print(f"Updated (atomic): {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
