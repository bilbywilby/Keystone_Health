#!/usr/bin/env python3
"""Zero-dependency secret scanner (Python standard library only).

Scans a working tree for structured credential patterns, PEM private keys,
password-bearing database URLs, and high-entropy assignments.  Supports inline
suppression, baselines, and text/JSON/SARIF output.

Exit codes: 0 = no new findings, 1 = findings, 2 = usage/IO error.
This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = frozenset(
    {
        ".git", "node_modules", "__pycache__", ".venv", "venv", "build",
        "dist", ".gradle", "backups", "exports", ".pytest_cache",
    }
)
MAX_FILE_BYTES = 2_000_000
MIN_ENTROPY = 4.2
MIN_ENTROPY_LENGTH = 20
PLACEHOLDER_MARKERS = (
    "example", "sample", "dummy", "placeholder", "changeme", "replace_me",
    "your_", "<your", "redacted", "removed", "fake", "mock", "test-", "todo",
    "xxxx",
)
SUPPRESS_RE = re.compile(r"(#\s*nosecret|secret-scan:\s*ignore)", re.IGNORECASE)

RULES: tuple[tuple[str, str, "re.Pattern[str]"], ...] = (
    ("aws_access_key", "high", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", "high", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("github_fine_grained", "high", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("slack_token", "high", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("stripe_secret", "high", re.compile(r"\bsk_live_[A-Za-z0-9]{16,}\b")),
    ("sendgrid_key", "high", re.compile(r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\b")),
    ("google_api_key", "high", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("openai_key", "medium", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("pem_private_key", "high", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    (
        "db_url_with_password",
        "high",
        re.compile(r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s:@/]+:[^\s@/]+@"),
    ),
)

ASSIGN_RE = re.compile(
    r"""(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|password|passwd|private[_-]?key)\b\s*[:=]\s*['"]?([A-Za-z0-9+/=_\-.]{20,})['"]?"""
)
BENIGN_VALUE_RE = re.compile(
    r"(?i)^(?:[0-9a-f]{32,}|[0-9a-f-]{36}|#[0-9a-f]{3,8}|v?\d+\.\d+\.\d+)$"
)


def shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    freq: dict[str, int] = {}
    for char in value:
        freq[char] = freq.get(char, 0) + 1
    total = len(value)
    return -sum((n / total) * math.log2(n / total) for n in freq.values())


def _placeholder(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in PLACEHOLDER_MARKERS)


def _redact(secret: str) -> str:
    if len(secret) <= 8:
        return "*" * len(secret)
    return secret[:4] + "*" * (len(secret) - 8) + secret[-4:]


def fingerprint(rule: str, rel_path: str, line: str) -> str:
    payload = f"{rule}\0{rel_path}\0{line.strip()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def _finding(
    rule: str, severity: str, rel_path: str, line_no: int, column: int, secret: str, line: str
) -> dict[str, object]:
    return {
        "rule": rule,
        "severity": severity,
        "path": rel_path,
        "line": line_no,
        "column": column,
        "match": _redact(secret),
        "fingerprint": fingerprint(rule, rel_path, line),
    }


def scan_text(
    rel_path: str, text: str, *, entropy: bool = True
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if SUPPRESS_RE.search(line):
            continue
        for rule, severity, pattern in RULES:
            for match in pattern.finditer(line):
                if _placeholder(line):
                    continue
                findings.append(
                    _finding(rule, severity, rel_path, line_no, match.start() + 1, match.group(0), line)
                )
        if not entropy:
            continue
        for match in ASSIGN_RE.finditer(line):
            value = match.group(1)
            if _placeholder(line) or _placeholder(value) or BENIGN_VALUE_RE.match(value):
                continue
            if len(value) >= MIN_ENTROPY_LENGTH and shannon_entropy(value) >= MIN_ENTROPY:
                findings.append(
                    _finding("high_entropy_assignment", "medium", rel_path, line_no, match.start(1) + 1, value, line)
                )
    return findings


def scan_path(root: str | Path, *, entropy: bool = True) -> list[dict[str, object]]:
    root_path = Path(root).resolve()
    if not root_path.is_dir():
        raise FileNotFoundError(f"scan root is not a directory: {root_path}")
    findings: list[dict[str, object]] = []
    for dirpath, dirnames, filenames in os.walk(root_path, topdown=True, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not (Path(dirpath) / d).is_symlink())
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if path.is_symlink():
                continue
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    continue
                data = path.read_bytes()
            except OSError:
                continue
            if b"\x00" in data[:4096]:
                continue
            rel_path = path.relative_to(root_path).as_posix()
            text = data.decode("utf-8", errors="replace")
            findings.extend(scan_text(rel_path, text, entropy=entropy))
    findings.sort(key=lambda item: (str(item["path"]), int(item["line"]), str(item["rule"])))
    return findings


def _load_baseline(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("fingerprints", []) if isinstance(payload, dict) else payload
    return {str(item) for item in entries}


def _write_baseline(path: Path, findings: list[dict[str, object]]) -> None:
    payload = {
        "version": 1,
        "fingerprints": sorted({str(item["fingerprint"]) for item in findings}),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def format_text(findings: list[dict[str, object]]) -> str:
    if not findings:
        return "secret_scan: no findings"
    lines = [f"secret_scan: {len(findings)} finding(s)"]
    for item in findings:
        lines.append(
            f"  {item['path']}:{item['line']}:{item['column']} "
            f"[{item['severity']}] {item['rule']} {item['match']}"
        )
    return "\n".join(lines)


def format_json(findings: list[dict[str, object]]) -> str:
    return json.dumps({"findings": findings, "count": len(findings)}, indent=2)


def format_sarif(findings: list[dict[str, object]]) -> str:
    rules = sorted({str(item["rule"]) for item in findings})
    results = [
        {
            "ruleId": item["rule"],
            "level": "error" if item["severity"] == "high" else "warning",
            "message": {"text": f"Potential secret ({item['rule']})"},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": item["path"]},
                        "region": {"startLine": item["line"], "startColumn": item["column"]},
                    }
                }
            ],
        }
        for item in findings
    ]
    payload = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {"driver": {"name": "secret_scan", "rules": [{"id": r} for r in rules]}},
                "results": results,
            }
        ],
    }
    return json.dumps(payload, indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zero-dependency secret scanner.")
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--format", choices=("text", "json", "sarif"), default="text")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--write-baseline", type=Path)
    parser.add_argument("--no-entropy", action="store_true")
    args = parser.parse_args(argv)

    try:
        findings = scan_path(args.root, entropy=not args.no_entropy)
    except (FileNotFoundError, OSError) as exc:
        print(f"secret_scan: error: {exc}", file=sys.stderr)
        return 2

    if args.write_baseline is not None:
        _write_baseline(args.write_baseline, findings)

    baseline = _load_baseline(args.baseline) if args.baseline else set()
    new_findings = [f for f in findings if str(f["fingerprint"]) not in baseline]

    if args.format == "json":
        print(format_json(new_findings))
    elif args.format == "sarif":
        print(format_sarif(new_findings))
    else:
        print(format_text(new_findings))

    return 1 if new_findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
