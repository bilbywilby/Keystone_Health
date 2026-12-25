#!/usr/bin/env python3
"""Verify provenance.jsonl, MANIFEST.sha256, and an APK SHA-256 side by side.

Exit codes (deterministic):
  0  every gate passed
  1  verification failure (JSONL/schema/monotonicity, manifest drift, APK mismatch)
  2  missing input, symlink refusal, or IO error

Precedence: a verification failure (1) outranks an input/IO problem (2).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_PROV_KEYS = (
    "timestamp_utc",
    "curated_count",
    "quarantined_count",
    "small_cell_suppressed",
)
SMALL_CELL_THRESHOLD = 5


def _lstat_kind(path: Path) -> str:
    """Return 'file', 'symlink', 'other' or 'missing' without following links."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "other"
    if stat.S_ISLNK(st.st_mode):
        return "symlink"
    if stat.S_ISREG(st.st_mode):
        return "file"
    return "other"


def _input_error(path: Path, label: str) -> str | None:
    kind = _lstat_kind(path)
    if kind == "missing":
        return f"{label}: missing file {path}"
    if kind == "symlink":
        return f"{label}: refusing symlink {path}"
    if kind != "file":
        return f"{label}: not a regular file {path}"
    return None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _strict_json_object(line: str) -> dict[str, Any]:
    def _reject_constant(token: str) -> Any:
        raise ValueError(f"non-finite JSON constant {token}")

    row = json.loads(line, parse_constant=_reject_constant)
    if not isinstance(row, dict):
        raise ValueError("not a JSON object")
    return row


def _parse_utc_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def verify_provenance(path: Path) -> tuple[str, dict[str, Any], list[str]]:
    errors: list[str] = []
    problem = _input_error(path, "provenance")
    if problem:
        return "input_error", {}, [problem]

    try:
        raw_lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except OSError as exc:
        return "input_error", {}, [f"provenance: unreadable {path} ({exc})"]
    if not raw_lines:
        return "fail", {}, [f"provenance: empty file {path}"]

    prev_ts: datetime | None = None
    last_row: dict[str, Any] = {}
    for idx, line in enumerate(raw_lines, start=1):
        try:
            row = _strict_json_object(line)
        except ValueError as exc:
            errors.append(f"provenance: line {idx} invalid JSON ({exc})")
            continue

        for key in REQUIRED_PROV_KEYS:
            if key not in row:
                errors.append(f"provenance: line {idx} missing {key}")

        ts_raw = row.get("timestamp_utc")
        ts = _parse_utc_timestamp(ts_raw)
        if ts is None:
            errors.append(f"provenance: line {idx} invalid timestamp_utc (must be ISO-8601)")
        else:
            if prev_ts is not None and ts < prev_ts:
                errors.append(f"provenance: line {idx} non-monotonic timestamp ({ts_raw})")
            prev_ts = ts

        counts: dict[str, int] = {}
        for cnt_key in ("curated_count", "quarantined_count"):
            val = row.get(cnt_key)
            if isinstance(val, bool) or not isinstance(val, int) or val < 0:
                errors.append(f"provenance: line {idx} invalid {cnt_key} (must be int >= 0)")
            else:
                counts[cnt_key] = val

        suppressed = row.get("small_cell_suppressed")
        if not isinstance(suppressed, bool):
            errors.append(f"provenance: line {idx} small_cell_suppressed must be bool")
        elif "curated_count" in counts:
            expected_suppressed = counts["curated_count"] < SMALL_CELL_THRESHOLD
            if suppressed != expected_suppressed:
                errors.append(
                    f"provenance: line {idx} small_cell_suppressed={suppressed} "
                    f"inconsistent with curated_count={counts['curated_count']}"
                )

        last_row = row

    summary = {
        "entries": len(raw_lines),
        "latest_timestamp_utc": last_row.get("timestamp_utc", ""),
        "latest_curated_count": last_row.get("curated_count"),
        "latest_quarantined_count": last_row.get("quarantined_count"),
        "latest_small_cell_suppressed": last_row.get("small_cell_suppressed"),
    }
    return ("pass" if not errors else "fail"), summary, errors


def _tracked_files(root: Path) -> list[str] | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return sorted(p.decode("utf-8") for p in proc.stdout.split(b"\x00") if p)


def _walk_files(root: Path) -> list[str]:
    """Fallback when git is unavailable: walk, skipping VCS and caches."""
    skip_names = {".git", "__pycache__", ".pytest_cache", ".gradle", "build"}
    found: list[str] = []
    for cur_root, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in skip_names)
        for name in sorted(files):
            if name.endswith(".pyc"):
                continue
            found.append((Path(cur_root) / name).relative_to(root).as_posix())
    return sorted(found)


def verify_manifest(root: Path, manifest_path: Path) -> tuple[str, dict[str, Any], list[str]]:
    errors: list[str] = []
    problem = _input_error(manifest_path, "manifest")
    if problem:
        return "input_error", {}, [problem]
    if _lstat_kind(root) != "file" and not root.is_dir():
        return "input_error", {}, [f"manifest: repo root missing {root}"]

    try:
        manifest_text = manifest_path.read_text(encoding="utf-8")
    except OSError as exc:
        return "input_error", {}, [f"manifest: unreadable {manifest_path} ({exc})"]

    expected: dict[str, str] = {}
    for lineno, line in enumerate(manifest_text.splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            errors.append(f"manifest: line {lineno} malformed entry")
            continue
        digest, rel = parts
        if not SHA256_RE.match(digest):
            errors.append(f"manifest: line {lineno} invalid sha256 for {rel}")
        if not rel or rel == manifest_path.name:
            errors.append(f"manifest: line {lineno} invalid/self-referential path {rel!r}")
        if rel in expected:
            errors.append(f"manifest: duplicate entry {rel}")
        expected[rel] = digest

    tracked = _tracked_files(root)
    if tracked is not None:
        candidates = tracked
        tracked_set = set(tracked)
    else:
        candidates = _walk_files(root)
        tracked_set = set(candidates)

    actual: dict[str, str] = {}
    for rel in candidates:
        if rel == manifest_path.name:
            continue
        full = root / rel
        kind = _lstat_kind(full)
        if kind == "symlink":
            errors.append(f"manifest: symlink in tree {rel}")
            continue
        if kind != "file":
            continue
        try:
            actual[rel] = _sha256_file(full)
        except OSError as exc:
            errors.append(f"manifest: unreadable {rel} ({exc})")

    missing = sorted(set(actual) - set(expected))
    extra = sorted(set(expected) - set(actual))
    mismatched = sorted(rel for rel in (set(expected) & set(actual)) if expected[rel] != actual[rel])

    if missing:
        errors.append(f"manifest: files missing from manifest ({len(missing)}): {', '.join(missing[:5])}")
    if extra:
        errors.append(f"manifest: manifest entries without file ({len(extra)}): {', '.join(extra[:5])}")
    if mismatched:
        errors.append(f"manifest: digest mismatches ({len(mismatched)}): {', '.join(mismatched[:5])}")

    summary = {
        "manifest_entries": len(expected),
        "verified_files": len(actual),
        "missing_from_manifest": len(missing),
        "extra_in_manifest": len(extra),
        "mismatched": len(mismatched),
        "source": "git" if tracked is not None else "walk",
    }
    return ("pass" if not errors else "fail"), summary, errors


def verify_apk(apk_path: Path, expected_sha256: str | None) -> tuple[str, dict[str, Any], list[str]]:
    errors: list[str] = []
    problem = _input_error(apk_path, "apk")
    if problem:
        return "input_error", {}, [problem]

    try:
        actual_sha = _sha256_file(apk_path)
        size_bytes = apk_path.stat().st_size
    except OSError as exc:
        return "input_error", {}, [f"apk: unreadable {apk_path} ({exc})"]

    if size_bytes <= 0:
        errors.append(f"apk: empty artifact {apk_path}")

    norm_expected = (expected_sha256 or "").strip().lower()
    matched: bool | None = None
    if norm_expected:
        if not SHA256_RE.match(norm_expected):
            errors.append("apk: expected sha256 must be 64 hex chars")
        else:
            matched = actual_sha == norm_expected
            if not matched:
                errors.append(f"apk: sha256 mismatch actual={actual_sha} expected={norm_expected}")

    summary = {
        "path": str(apk_path),
        "size_bytes": size_bytes,
        "sha256": actual_sha,
        "expected_match": matched,
    }
    return ("pass" if not errors else "fail"), summary, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Side-by-side release gate verifier.")
    parser.add_argument("--repo-root", type=Path, required=True, help="Repository root containing MANIFEST.sha256")
    parser.add_argument("--manifest", type=Path, help="Override path to MANIFEST.sha256")
    parser.add_argument("--provenance", type=Path, required=True, help="Path to manifests/provenance.jsonl")
    parser.add_argument("--apk", type=Path, required=True, help="Path to APK artifact")
    parser.add_argument("--apk-sha256", default="", help="Expected 64-hex SHA-256 for APK")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    manifest_path = args.manifest or (args.repo_root / "MANIFEST.sha256")

    prov_status, prov_sum, prov_err = verify_provenance(args.provenance)
    man_status, man_sum, man_err = verify_manifest(args.repo_root, manifest_path)
    apk_status, apk_sum, apk_err = verify_apk(args.apk, args.apk_sha256)

    statuses = (prov_status, man_status, apk_status)
    if "fail" in statuses:
        exit_code = 1
    elif "input_error" in statuses:
        exit_code = 2
    else:
        exit_code = 0

    report = {
        "passed": exit_code == 0,
        "exit_code": exit_code,
        "gates": {
            "provenance": {"status": prov_status, "summary": prov_sum, "errors": prov_err},
            "manifest": {"status": man_status, "summary": man_sum, "errors": man_err},
            "apk": {"status": apk_status, "summary": apk_sum, "errors": apk_err},
        },
    }

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print("GATE          STATUS  DETAILS")
        for name, status, summary in (
            ("provenance", prov_status, prov_sum),
            ("manifest", man_status, man_sum),
            ("apk", apk_status, apk_sum),
        ):
            label = {"pass": "PASS", "fail": "FAIL", "input_error": "INPUT"}[status]
            print(f"{name:<13} {label:<6}  {json.dumps(summary, sort_keys=True)}")
        for err in prov_err + man_err + apk_err:
            print(f"ERROR: {err}", file=sys.stderr)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
