#!/usr/bin/env python3
"""Render docs/CITATIONS.md (APA 7) from docs/research/papers.json.

Offline and deterministic:
  * verified entries hyperlink their DOI (the primary source of record);
  * unverified entries show the identifier as plain text with a pending note;
  * only https://doi.org links are permitted, and no local paths or PDF names
    may appear in the output.

Usage:
  python3 scripts/render_citations.py             # write docs/CITATIONS.md
  python3 scripts/render_citations.py --stdout    # print only
  python3 scripts/render_citations.py --check     # fail if the page is stale
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
INDEX_PATH = REPO_ROOT / "docs" / "research" / "papers.json"
DEFAULT_OUTPUT = REPO_ROOT / "docs" / "CITATIONS.md"

DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
FORBIDDEN_PATTERNS = (
    re.compile(r"\.pdf\b", re.IGNORECASE),
    re.compile(r"(?<![\w/])~/"),
    re.compile(r"/(?:home|Users)/"),
    re.compile(r"\.cache\b"),
    re.compile(r"/data/user/0"),
)


class CitationError(RuntimeError):
    """Invalid index or rendered content."""


def load_papers(path: Path) -> list[dict[str, Any]]:
    if path.is_symlink() or not path.is_file():
        raise CitationError(f"invalid index file: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    papers = data.get("papers") if isinstance(data, dict) else None
    if not isinstance(papers, list) or not papers:
        raise CitationError("index must contain a non-empty 'papers' list")
    return papers


def _apa_author(name: str) -> str:
    """Convert 'Given Family' to 'Family, G.'; keep an already-comma form."""
    name = " ".join(name.split())
    if "," in name:
        return name
    parts = name.split(" ")
    if len(parts) == 1:
        return name
    family = parts[-1]
    initials = " ".join(f"{token[0]}." for token in parts[:-1])
    return f"{family}, {initials}"


def format_authors(authors: Sequence[str]) -> str:
    if not authors:
        raise CitationError("entry has no authors")
    apa = [_apa_author(author) for author in authors]
    if len(apa) == 1:
        return apa[0]
    if len(apa) == 2:
        return f"{apa[0]} & {apa[1]}"
    return ", ".join(apa[:-1]) + ", & " + apa[-1]


def sort_key(paper: dict[str, Any]) -> tuple[str, int, str]:
    surname = paper["authors"][0].split(",")[0].strip().casefold()
    return surname, int(paper.get("year", 0)), str(paper.get("id", ""))


def render_entry(paper: dict[str, Any]) -> str:
    authors = paper.get("authors")
    if not isinstance(authors, list) or not authors:
        raise CitationError(f"{paper.get('id', '<unknown>')}: missing authors")
    year = paper.get("year")
    if not isinstance(year, int):
        raise CitationError(f"{paper.get('id', '<unknown>')}: missing year")
    title = str(paper.get("title", "")).strip().rstrip(".")
    venue = str(paper.get("venue", "")).strip()
    if not title or not venue:
        raise CitationError(f"{paper.get('id', '<unknown>')}: missing title or venue")

    line = f"{format_authors(authors)} ({year}). {title}. *{venue}*."

    identifier = str(paper.get("identifier", "") or "").strip()
    identifier_type = paper.get("identifier_type")
    verified = bool(paper.get("verified"))
    if identifier_type == "doi" and DOI_RE.match(identifier):
        url = f"https://doi.org/{identifier}"
        line += f" [{url}]({url})" if verified else f" {url} _(unverified; resolve before citing)_"
    elif identifier_type == "url" and identifier.startswith("https://"):
        line += f" [{identifier}]({identifier})" if verified else f" {identifier} _(unverified)_"
    return line


def render_page(papers: list[dict[str, Any]]) -> str:
    ordered = sorted(papers, key=sort_key)
    header = (
        "# References (APA 7)\n\n"
        "Generated from `docs/research/papers.json`; policy in `docs/RESEARCH.md`.\n"
        "Only verified entries hyperlink their identifier. No PDFs are stored in this repository.\n\n"
    )
    return header + "\n\n".join(render_entry(p) for p in ordered) + "\n"


def lint_page(text: str) -> None:
    problems: list[str] = []
    for pattern in FORBIDDEN_PATTERNS:
        if pattern.search(text):
            problems.append(f"forbidden pattern {pattern.pattern!r}")
    if "http://" in text:
        problems.append("plain http URL")
    for href in re.findall(r"\]\((https?://[^)]+)\)", text):
        if not href.startswith("https://doi.org/"):
            problems.append(f"non-primary link {href!r}")
    if problems:
        raise CitationError("; ".join(problems))


def write_atomic(path: Path, text: str) -> None:
    if path.is_symlink():
        raise CitationError(f"refusing symlink target: {path}")
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--index", type=Path, default=INDEX_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--stdout", action="store_true")
    parser.add_argument("--check", action="store_true", help="fail if the output file is stale")
    args = parser.parse_args(argv)

    try:
        text = render_page(load_papers(args.index))
        lint_page(text)
    except (CitationError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.stdout:
        sys.stdout.write(text)
        return 0
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.is_file() else None
        if current != text:
            print(f"error: {args.output} is stale; run without --check", file=sys.stderr)
            return 1
        print(f"citations OK: {args.output}", file=sys.stderr)
        return 0

    write_atomic(args.output, text)
    print(f"wrote {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
