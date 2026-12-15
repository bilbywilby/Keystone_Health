#!/usr/bin/env python3
"""Golden Repository configuration generator (basic version saved from chat)."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import pathlib
import sys
from datetime import datetime, timezone
from typing import Any

import requests
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "repos.json"
SCHEMA_FILE = ROOT / "schema" / "repo_schema.json"
OUTPUT_DIR = ROOT / "output"
OUTPUT_FILE = OUTPUT_DIR / "config.json"

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)


def load_json(path: pathlib.Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def validate(data: dict, schema: dict) -> None:
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
    if errors:
        for err in errors:
            location = ".".join(str(x) for x in err.path)
            log.error("%s: %s", location or "<root>", err.message)
        raise SystemExit(1)


def sha256_json(obj: Any) -> str:
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def normalize_repo(repo: dict) -> dict:
    return {
        "name": repo["name"].strip(),
        "url": repo["url"].rstrip("/"),
        "pubkey": repo["pubkey"].lower(),
        "enabled": repo.get("enabled", True),
        "priority": repo.get("priority", 100),
        "description": repo.get("description", "").strip(),
        "categories": sorted(set(repo.get("categories", []))),
        "mirror_urls": sorted(set(repo.get("mirror_urls", []))),
        "source": repo.get("source", ""),
        "last_verified": repo.get("last_verified"),
        "notes": repo.get("notes", ""),
    }


def build_export(data: dict) -> dict:
    repositories = [normalize_repo(r) for r in data["repositories"] if r.get("enabled", True)]
    repositories.sort(key=lambda r: (r["priority"], r["name"].lower()))
    export = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "repository_count": len(repositories),
        "repositories": repositories,
    }
    export["sha256"] = sha256_json(export)
    return export


def write_output(config: dict):
    OUTPUT_DIR.mkdir(exist_ok=True)
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    log.info("Wrote %s", OUTPUT_FILE)


def upload(config: dict):
    endpoint = os.getenv("VANTAGE_ENDPOINT")
    token = os.getenv("VANTAGE_TOKEN")
    if not endpoint:
        log.info("No VANTAGE_ENDPOINT configured.")
        return
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = requests.post(endpoint, json=config, headers=headers, timeout=30)
    response.raise_for_status()
    log.info("Deployment successful (%s)", response.status_code)


def main():
    log.info("Loading repository data...")
    data = load_json(DATA_FILE)
    log.info("Loading schema...")
    schema = load_json(SCHEMA_FILE)
    log.info("Validating...")
    validate(data, schema)
    log.info("Validation successful.")
    export = build_export(data)
    write_output(export)
    upload(export)
    log.info("Done.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception:
        log.exception("Fatal error")
        sys.exit(1)
