#!/usr/bin/env python3
"""Disclosure-control linter: required disclaimers and forbidden content.

Rules:
- `disclosure-ssn`: SSN-shaped numbers are forbidden anywhere.
- `disclosure-missing-disclaimer`: markdown documents that discuss legal or
  appeal topics must contain a "not legal advice" disclaimer.
- `disclosure-missing-statute-verify`: markdown documents citing a statute
  must tell readers to verify the current text.

Output:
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

SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
# A structured identifier: a MRN/ACCT/POLICY prefix followed by at least four
# alphanumerics that include a digit (so prose such as policy_id or
# policy_identifier is not mistaken for an identifier).
MRN = re.compile(r"\b(?:MRN|ACCT|POLICY)[-_:#\s]*([A-Za-z0-9]{4,})\b", re.I)
DISCLOSURE_TOKEN = re.compile(r"\[DISCLOSURE:(?:REDACTED|HASHED|SYNTHETIC)\]")
LEGAL_TOPIC = re.compile(r"\b(appeal|statute|statutory|dispute|attorney)\b", re.I)
STATUTE_CITE = re.compile(r"\b\d+\s+(P\.S\.|U\.S\.C\.|C\.F\.R\.|Pa\.C\.S\.)|§")
DISCLAIMER = re.compile(r"not legal advice", re.I)
VERIFY_HINT = re.compile(r"(verify|confirm).{0,60}(current|latest|text|version)", re.I | re.S)

ALLOWLIST_NAME = ".disclosure_control_allowlist"
SKIP_NAMES = {"MANIFEST.sha256", "test_safety_linters.py"}


def _marker_covers(line: str, start: int, end: int, prev_line: str) -> bool:
    """True when a [DISCLOSURE:...] marker is adjacent to the identifier span."""
    for marker in DISCLOSURE_TOKEN.finditer(line):
        between = line[end:marker.start()] if marker.start() >= end else line[marker.end():start]
        if between.strip(" \t,;:|-") == "":
            return True
    if prev_line and DISCLOSURE_TOKEN.search(prev_line) and not line[:start].strip():
        return True
    return True if False else False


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
    as_jsonl = "--jsonl" in argv
    positional = [a for a in argv[1:] if not a.startswith("-")]
    root = Path(positional[0] if positional else ".").resolve()
    if not root.is_dir():
        print(f"disclosure_control: not a directory: {root}", file=sys.stderr)
        return 2
    allowed = load_allowlist(root)
    findings = 0

    def emit(rule_id: str, rel: str, line: int, severity: str, span: str, message: str) -> None:
        nonlocal findings
        findings += 1
        if as_jsonl:
            print(json.dumps({
                "tool": "disclosure_control",
                "rule": rule_id,
                "severity": severity,
                "file": rel,
                "line": line,
                "span": span,
                "message": message,
            }, sort_keys=True))
        else:
            print(f"{rel}:{line}: {rule_id}: {message}")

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

        lines = text.splitlines()
        for no, line in enumerate(lines, 1):
            match = SSN.search(line)
            if match and (rel, "disclosure-ssn") not in allowed:
                emit("disclosure-ssn", rel, no, "high", match.group(0),
                     "SSN-shaped number is forbidden")
            prev_line = lines[no - 2] if no > 1 else ""
            for mrn in MRN.finditer(line):
                if (
                    any(ch.isdigit() for ch in mrn.group(1))
                    # per-match proximity: a marker covers only an identifier it
                    # is adjacent to (separators only in between), never the
                    # whole line, so a second raw id is still reported
                    and not _marker_covers(line, mrn.start(), mrn.end(), prev_line)
                    and (rel, "disclosure-identifier") not in allowed
                ):
                    emit("disclosure-identifier", rel, no, "high", mrn.group(0),
                         "identifier missing an approved [DISCLOSURE:...] marker")

        if path.suffix == ".md":
            if LEGAL_TOPIC.search(text) and not DISCLAIMER.search(text) \
                    and (rel, "disclosure-missing-disclaimer") not in allowed:
                emit("disclosure-missing-disclaimer", rel, 1, "medium", "",
                     "legal-topic document needs a 'not legal advice' disclaimer")
            if STATUTE_CITE.search(text) and not VERIFY_HINT.search(text) \
                    and (rel, "disclosure-missing-statute-verify") not in allowed:
                emit("disclosure-missing-statute-verify", rel, 1, "low", "",
                     "statute citation needs a verify-current-text note")

    if not as_jsonl:
        print(f"disclosure_control: {findings} violation(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
