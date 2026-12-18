#!/usr/bin/env python3
"""Legal-language safety linter: forbidden absolute, advisory or coercive phrasing.

Scans tracked text files and prints `file:line: message` findings.
Exit code 0 when clean, 1 on findings, 2 on usage errors.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

RULES = [
    ("legal-absolute-guarantee", re.compile(r"\bguarantee(d|s)?\b", re.I),
     "avoid absolute guarantees in legal language"),
    ("legal-outcome-promise", re.compile(r"\bwill win\b", re.I),
     "avoid outcome promises"),
    ("legal-claim-attorney", re.compile(r"\bwe are (your |a )?(lawyer|attorney)s?\b", re.I),
     "do not claim to be the user's attorney"),
    ("legal-coercive-payment", re.compile(r"\b(immediately (pay|respond)|pay now or)\b", re.I),
     "avoid coercive payment language"),
    ("legal-privilege-claim", re.compile(r"\battorney-client privileg\w*\b", re.I),
     "do not assert attorney-client privilege"),
]

TEXT_SUFFIXES = {
    ".md", ".txt", ".kt", ".kts", ".py", ".json", ".html", ".css", ".sh",
    ".gradle", ".xml", ".yml", ".yaml", ".csv",
}
SKIP_NAMES = {"MANIFEST.sha256", "test_rfc8032_vectors.py"}
ALLOWLIST_NAME = ".legal_language_allowlist"


def tracked_files(root: Path) -> list[str]:
    try:
        raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=str(root))
    except (subprocess.CalledProcessError, FileNotFoundError):
        return sorted(
            str(p.relative_to(root)) for p in root.rglob("*")
            if p.is_file() and ".git" not in p.parts
        )
    return [p.decode() for p in raw.split(b"\x00") if p]


def load_allowlist(root: Path) -> set[tuple[str, str]]:
    path = root / ALLOWLIST_NAME
    allowed: set[tuple[str, str]] = set()
    if not path.is_file():
        return allowed
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) == 2:
            allowed.add((parts[0], parts[1]))
    return allowed


def main(argv: list[str]) -> int:
    root = Path(argv[1] if len(argv) > 1 else ".").resolve()
    if not root.is_dir():
        print(f"legal_language: not a directory: {root}", file=sys.stderr)
        return 2
    allowed = load_allowlist(root)
    violations = 0
    for rel in tracked_files(root):
        path = root / rel
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES or path.name in SKIP_NAMES:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for no, line in enumerate(lines, 1):
            for rule_id, pattern, message in RULES:
                if pattern.search(line) and (rel, rule_id) not in allowed:
                    print(f"{rel}:{no}: {rule_id}: {message}")
                    violations += 1
    print(f"legal_language: {violations} violation(s)")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
