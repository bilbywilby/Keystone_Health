#!/usr/bin/env python3
"""Legal-language safety linter: forbidden absolute, advisory or coercive phrasing.

Scans tracked text files and reports findings:
  file:line: rule-id: message          (default)
  {"file": ..., "line": ..., ...}       (--jsonl, one object per line)

Exit codes: 0 clean, 1 findings, 2 usage/config error.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

# rule id, pattern, message, severity
RULES = [
    ("legal-absolute-guarantee", re.compile(r"\b(?<!not )(?<!no )(?<!never )guarantee(d|s)?\b", re.I),
     "avoid absolute guarantees in legal language", "medium"),
    ("legal-outcome-promise", re.compile(r"\bwill win\b", re.I),
     "avoid outcome promises", "high"),
    ("legal-claim-attorney", re.compile(r"\bwe are (your |a )?(lawyer|attorney)s?\b", re.I),
     "do not claim to be the user's attorney", "high"),
    ("legal-coercive-payment", re.compile(r"\b(immediately (pay|respond)|pay now or)\b", re.I),
     "avoid coercive payment language", "medium"),
    ("legal-privilege-claim", re.compile(r"\battorney-client privileg\w*\b", re.I),
     "do not assert attorney-client privilege", "high"),
    ("legal-unqualified-advice", re.compile(r"\b(you must file|your legal right is|this constitutes legal advice)\b", re.I),
     "unqualified legal advice phrasing", "high"),
    ("legal-outcome-guarantee", re.compile(r"\b(?<!not )(?<!no )(?<!never )(guaranteed to win|100% chance of recovery|assured dismissal)\b", re.I),
     "outcome guarantee phrasing", "high"),
]

ALLOWED_DISCLAIMERS = (
    re.compile(r"\bnot legal advice\b", re.I),
    re.compile(r"\binformational purposes only\b", re.I),
)

TEXT_SUFFIXES = {
    ".md", ".txt", ".kt", ".kts", ".py", ".json", ".html", ".css", ".sh",
    ".gradle", ".xml", ".yml", ".yaml", ".csv",
}
SKIP_NAMES = {
    "MANIFEST.sha256", "test_rfc8032_vectors.py",
    "legal_language.py", "disclosure_control.py", "test_safety_linters.py",
}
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
    as_jsonl = "--jsonl" in argv
    positional = [a for a in argv[1:] if not a.startswith("-")]
    root = Path(positional[0] if positional else ".").resolve()
    if not root.is_dir():
        print(f"legal_language: not a directory: {root}", file=sys.stderr)
        return 2

    allowed = load_allowlist(root)
    findings = 0
    for rel in tracked_files(root):
        path = root / rel
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES or path.name in SKIP_NAMES:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for no, line in enumerate(lines, 1):
            if any(d.search(line) for d in ALLOWED_DISCLAIMERS):
                continue
            for rule_id, pattern, message, severity in RULES:
                match = pattern.search(line)
                if match and (rel, rule_id) not in allowed:
                    findings += 1
                    if as_jsonl:
                        print(json.dumps({
                            "tool": "legal_language",
                            "rule": rule_id,
                            "severity": severity,
                            "file": rel,
                            "line": no,
                            "span": match.group(0),
                            "message": message,
                        }, sort_keys=True))
                    else:
                        print(f"{rel}:{no}: {rule_id}: {message}")
    if not as_jsonl:
        print(f"legal_language: {findings} violation(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
