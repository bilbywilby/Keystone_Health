#!/usr/bin/env python3
"""Disclosure-control linter: required disclaimers and forbidden content.

Rules:
- `disclosure-ssn`: SSN-shaped numbers are forbidden anywhere.
- `disclosure-missing-disclaimer`: markdown documents that discuss legal or
  appeal topics must contain a "not legal advice" disclaimer.
- `disclosure-missing-statute-verify`: markdown documents citing a statute
  must tell readers to verify the current text.

Prints `file:line: message` findings. Exit 0 clean, 1 findings, 2 usage errors.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
LEGAL_TOPIC = re.compile(r"\b(appeal|statute|statutory|dispute|attorney)\b", re.I)
STATUTE_CITE = re.compile(r"\b\d+\s+(P\.S\.|U\.S\.C\.|C\.F\.R\.)\b|§")
DISCLAIMER = re.compile(r"not legal advice", re.I)
VERIFY_HINT = re.compile(r"(verify|confirm).{0,60}(current|latest|text|version)", re.I | re.S)

ALLOWLIST_NAME = ".disclosure_control_allowlist"
SKIP_NAMES = {"MANIFEST.sha256"}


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
    if not path.is_file():
        return set()
    allowed: set[tuple[str, str]] = set()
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
        print(f"disclosure_control: not a directory: {root}", file=sys.stderr)
        return 2
    allowed = load_allowlist(root)
    violations = 0

    for rel in tracked_files(root):
        path = root / rel
        if not path.is_file() or path.name in SKIP_NAMES:
            continue
        if path.suffix not in {".md", ".txt", ".json", ".py", ".kt", ".sh", ".html"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        for no, line in enumerate(text.splitlines(), 1):
            if SSN.search(line) and (rel, "disclosure-ssn") not in allowed:
                print(f"{rel}:{no}: disclosure-ssn: SSN-shaped number is forbidden")
                violations += 1

        if path.suffix == ".md":
            if LEGAL_TOPIC.search(text) and not DISCLAIMER.search(text) \
                    and (rel, "disclosure-missing-disclaimer") not in allowed:
                print(f"{rel}:1: disclosure-missing-disclaimer: legal-topic document needs a 'not legal advice' disclaimer")
                violations += 1
            if STATUTE_CITE.search(text) and not VERIFY_HINT.search(text) \
                    and (rel, "disclosure-missing-statute-verify") not in allowed:
                print(f"{rel}:1: disclosure-missing-statute-verify: statute citation needs a verify-current-text note")
                violations += 1

    print(f"disclosure_control: {violations} violation(s)")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
