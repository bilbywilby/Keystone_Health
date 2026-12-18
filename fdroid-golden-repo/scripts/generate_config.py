#!/usr/bin/env python3
"""Validate F-Droid repository definitions and render configuration.

The fingerprints in data/repos.json are configuration inputs. They must come
from the official repository source or the F-Droid client, and are compared
here only against values you supply with --check.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "repos.json"
FINGERPRINT_PATTERN = re.compile(r"^[0-9A-F]{64}$")
FORMATS = ("text", "json", "markdown", "urls")


class SchemaError(ValueError):
    """Raised when repos.json does not match the expected schema."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SchemaError(message)


def validate_payload(payload: object) -> dict[str, Any]:
    _require(isinstance(payload, dict), "root must be a JSON object")
    assert isinstance(payload, dict)

    version = payload.get("version")
    _require(
        isinstance(version, str) and bool(version.strip()),
        "version must be a non-empty string",
    )

    last_updated = payload.get("last_updated")
    _require(isinstance(last_updated, str), "last_updated must be a string")
    try:
        date.fromisoformat(last_updated)
    except ValueError as exc:
        raise SchemaError(f"last_updated must be YYYY-MM-DD: {last_updated!r}") from exc

    repositories = payload.get("repositories")
    _require(
        isinstance(repositories, list) and bool(repositories),
        "repositories must be a non-empty list",
    )
    assert isinstance(repositories, list)

    cleaned: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    seen_urls: set[str] = set()

    for index, repo in enumerate(repositories):
        where = f"repositories[{index}]"
        _require(isinstance(repo, dict), f"{where} must be an object")
        assert isinstance(repo, dict)

        name = repo.get("name")
        url = repo.get("url")
        fingerprint = repo.get("fingerprint")
        tags = repo.get("tags", [])

        _require(isinstance(name, str) and bool(name.strip()), f"{where}.name is required")
        _require(
            isinstance(url, str) and url.startswith("https://"),
            f"{where}.url must be an https URL",
        )
        _require(
            isinstance(fingerprint, str)
            and bool(FINGERPRINT_PATTERN.fullmatch(fingerprint.strip().upper())),
            f"{where}.fingerprint must be 64 hex characters",
        )
        _require(
            isinstance(tags, list)
            and all(isinstance(tag, str) and tag.strip() for tag in tags),
            f"{where}.tags must be a list of non-empty strings",
        )

        assert isinstance(name, str) and isinstance(url, str)
        assert isinstance(fingerprint, str) and isinstance(tags, list)

        clean_name = name.strip()
        clean_url = url.strip().rstrip("/")
        if clean_name.casefold() in seen_names:
            raise SchemaError(f"duplicate repository name: {clean_name!r}")
        if clean_url in seen_urls:
            raise SchemaError(f"duplicate repository url: {clean_url!r}")
        seen_names.add(clean_name.casefold())
        seen_urls.add(clean_url)

        cleaned.append(
            {
                "name": clean_name,
                "url": clean_url,
                "fingerprint": fingerprint.strip().upper(),
                "tags": sorted({tag.strip().lower() for tag in tags}),
            }
        )

    return {
        "version": version.strip(),
        "last_updated": last_updated,
        "repositories": cleaned,
    }


def load_repositories(path: Path) -> dict[str, Any]:
    return validate_payload(json.loads(path.read_text(encoding="utf-8")))


def render_text(payload: dict[str, Any]) -> str:
    lines: list[str] = []
    for repo in payload["repositories"]:
        lines.append(repo["name"])
        lines.append(f"  url:         {repo['url']}")
        lines.append(f"  fingerprint: {repo['fingerprint']}")
        lines.append(f"  tags:        {', '.join(repo['tags']) or '-'}")
    return "\n".join(lines) + "\n"


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "| Name | URL | Fingerprint | Tags |",
        "| --- | --- | --- | --- |",
    ]
    for repo in payload["repositories"]:
        lines.append(
            f"| {repo['name']} | {repo['url']} | `{repo['fingerprint']}` | "
            f"{', '.join(repo['tags']) or '-'} |"
        )
    return "\n".join(lines) + "\n"


def render_urls(payload: dict[str, Any]) -> str:
    return "".join(f"{repo['url']}\n" for repo in payload["repositories"])


def render_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


RENDERERS = {
    "text": render_text,
    "markdown": render_markdown,
    "urls": render_urls,
    "json": render_json,
}


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, path)
    except BaseException:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="generate_config.py",
        description="Validate F-Droid repository definitions and render them.",
    )
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--format", choices=FORMATS, default="text")
    parser.add_argument("--output", type=Path, help="write atomically at 0600")
    parser.add_argument("--tag", help="only repositories with this tag")
    parser.add_argument(
        "--check",
        metavar="NAME=FINGERPRINT",
        help="compare a configured fingerprint (exit 1 on mismatch)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        payload = load_repositories(args.data)
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.check:
        name, separator, supplied = args.check.partition("=")
        if not separator:
            print("error: --check expects NAME=FINGERPRINT", file=sys.stderr)
            return 2
        match = next(
            (
                repo
                for repo in payload["repositories"]
                if repo["name"].casefold() == name.strip().casefold()
            ),
            None,
        )
        if match is None:
            print(f"error: unknown repository: {name!r}", file=sys.stderr)
            return 2
        expected = supplied.strip().upper()
        if match["fingerprint"] != expected:
            print(
                f"error: fingerprint mismatch for {match['name']}: "
                f"configured {match['fingerprint']}, supplied {expected}",
                file=sys.stderr,
            )
            return 1
        print(f"OK: {match['name']} fingerprint matches")

    repositories = payload["repositories"]
    if args.tag:
        wanted = args.tag.strip().lower()
        repositories = [repo for repo in repositories if wanted in repo["tags"]]
        if not repositories:
            print(f"error: no repositories tagged {args.tag!r}", file=sys.stderr)
            return 2

    view = {**payload, "repositories": repositories}
    rendered = RENDERERS[args.format](view)
    if args.output:
        write_atomic(args.output, rendered)
        print(f"wrote {args.output}", file=sys.stderr)
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
