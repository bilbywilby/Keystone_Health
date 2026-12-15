#!/usr/bin/env python3
"""Validate docs/research/papers.json and any locally cached paper files.

Checks:
  * schema and required fields, unique slug ids
  * DOI or https URL format per identifier_type
  * no filesystem paths or .pdf filenames stored in the index
  * verified entries must carry a retrieval date
  * locally cached PDFs (cache dir, outside the repo) match a recorded SHA-256
    when one is present in the index

Usage:
  python3 scripts/verify_research_index.py [--index PATH] [--cache-dir DIR] [--strict]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DEFAULT_INDEX = Path(__file__).resolve().parent.parent / "docs" / "research" / "papers.json"
DEFAULT_CACHE = Path.home() / ".cache" / "keystone-research"

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,80}$")
DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
URL_RE = re.compile(r"^https://\S+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate(index: dict, cache_dir: Path) -> tuple[list[str], int, int]:
    errors: list[str] = []
    papers = index.get("papers")
    if not isinstance(papers, list) or not papers:
        return (["papers must be a non-empty list"], 0, 0)

    seen: set[str] = set()
    verified_count = 0

    for position, paper in enumerate(papers):
        where = f"papers[{position}]"
        if not isinstance(paper, dict):
            errors.append(f"{where}: must be an object")
            continue

        paper_id = paper.get("id")
        if not isinstance(paper_id, str) or not SLUG_RE.match(paper_id):
            errors.append(f"{where}: invalid id {paper_id!r}")
            continue
        if paper_id in seen:
            errors.append(f"{where}: duplicate id {paper_id!r}")
        seen.add(paper_id)

        for field_name in ("title", "venue"):
            if not isinstance(paper.get(field_name), str) or not paper[field_name].strip():
                errors.append(f"{where}: missing {field_name}")

        authors = paper.get("authors")
        if not isinstance(authors, list) or not authors or not all(
            isinstance(author, str) and author.strip() for author in authors
        ):
            errors.append(f"{where}: authors must be a non-empty list of strings")

        year = paper.get("year")
        if not isinstance(year, int) or not 1900 <= year <= 2100:
            errors.append(f"{where}: invalid year {year!r}")

        topics = paper.get("topics")
        if not isinstance(topics, list) or not all(isinstance(topic, str) for topic in topics):
            errors.append(f"{where}: topics must be a list of strings")

        identifier_type = paper.get("identifier_type")
        identifier = paper.get("identifier")
        if identifier_type not in {"doi", "url"}:
            errors.append(f"{where}: identifier_type must be doi or url")
        elif not isinstance(identifier, str):
            errors.append(f"{where}: identifier must be a string")
        elif identifier_type == "doi" and not DOI_RE.match(identifier):
            errors.append(f"{where}: malformed DOI {identifier!r}")
        elif identifier_type == "url" and not URL_RE.match(identifier):
            errors.append(f"{where}: identifier must be an https URL")

        if not isinstance(paper.get("verified"), bool):
            errors.append(f"{where}: verified must be a boolean")
        elif paper["verified"]:
            verified_count += 1
            if not DATE_RE.match(str(paper.get("verified_date", ""))):
                errors.append(f"{where}: verified entries need verified_date YYYY-MM-DD")

        for key, value in paper.items():
            if isinstance(value, str) and (value.lower().endswith(".pdf") or value.startswith("/")):
                errors.append(f"{where}.{key}: must not store local paths or PDF filenames")

        recorded_sha = paper.get("local_sha256")
        if recorded_sha is not None:
            if not isinstance(recorded_sha, str) or not SHA256_RE.match(recorded_sha):
                errors.append(f"{where}: local_sha256 must be 64 lowercase hex")
            else:
                cached = cache_dir / f"{paper_id}.pdf"
                if not cached.is_file():
                    errors.append(f"{where}: local_sha256 recorded but {cached} is missing")
                elif sha256_file(cached) != recorded_sha:
                    errors.append(f"{where}: cached PDF digest does not match local_sha256")

    return errors, verified_count, len(papers)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--strict", action="store_true", help="fail if any paper is unverified")
    args = parser.parse_args(argv)

    if args.index.is_symlink() or not args.index.is_file():
        print(f"error: invalid index file: {args.index}", file=sys.stderr)
        return 2

    try:
        index = json.loads(args.index.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return 2

    errors, verified_count, total = validate(index, args.cache_dir)
    for message in errors:
        print(f"error: {message}", file=sys.stderr)

    if errors:
        return 1

    print(f"research index OK: {total} entries, {verified_count} verified, {total - verified_count} unverified")
    if args.strict and verified_count != total:
        print("error: --strict requires every entry to be verified", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
