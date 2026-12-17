from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from mini_app.bounds import (
    BoundsValidationError,
    ExportBounds,
    resolve_within_root,
    validate_relative_artifact_path,
)

_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


@dataclass(frozen=True)
class ArtifactVerification:
    rel_path: str
    status: str  # MATCH | MISMATCH | MISSING | EXTRA
    expected_sha256: str | None
    actual_sha256: str | None
    size_bytes: int | None


def compute_sha256_bounded(file_path: Path, max_bytes: int) -> tuple[str, int]:
    if not file_path.is_file():
        raise BoundsValidationError(f"Target is not a regular file: {file_path}")
    size_bytes = file_path.stat().st_size
    if size_bytes > max_bytes:
        raise BoundsValidationError(
            f"File size {size_bytes} exceeds max_file_bytes={max_bytes}: {file_path.name}"
        )

    digest = hashlib.sha256()
    read_total = 0
    with file_path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            read_total += len(chunk)
            if read_total > max_bytes:
                raise BoundsValidationError(
                    f"Streamed size exceeded max_file_bytes={max_bytes}: {file_path.name}"
                )
            digest.update(chunk)

    return digest.hexdigest().lower(), read_total


def parse_manifest(manifest_path: Path, bounds: ExportBounds) -> dict[str, str]:
    if not manifest_path.is_file():
        raise BoundsValidationError(f"MANIFEST.sha256 not found: {manifest_path}")
    raw = manifest_path.read_bytes()
    if len(raw) > bounds.max_manifest_bytes:
        raise BoundsValidationError(
            f"Manifest size {len(raw)} exceeds max_manifest_bytes={bounds.max_manifest_bytes}"
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BoundsValidationError("MANIFEST.sha256 is not valid UTF-8.") from exc

    entries: dict[str, str] = {}
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.rstrip("\r")
        if not line.strip():
            continue
        if len(line) < 67 or line[64] != " " or line[65] not in (" ", "*"):
            raise BoundsValidationError(f"Malformed manifest entry on line {line_no}.")
        digest_hex = line[:64].lower()
        rel_path = line[66:]
        if not _SHA256_RE.match(digest_hex):
            raise BoundsValidationError(f"Invalid SHA-256 hex digest on line {line_no}.")
        validate_relative_artifact_path(rel_path, max_depth=bounds.max_path_depth)
        if rel_path in entries:
            raise BoundsValidationError(f"Duplicate manifest path on line {line_no}: {rel_path}")
        entries[rel_path] = digest_hex

    if len(entries) > bounds.max_artifacts:
        raise BoundsValidationError(
            f"Manifest entries ({len(entries)}) exceed max_artifacts={bounds.max_artifacts}"
        )
    return entries


def collect_disk_artifacts(export_dir: Path, bounds: ExportBounds) -> list[str]:
    root = export_dir.resolve()
    if not root.is_dir():
        raise BoundsValidationError(f"Export directory does not exist: {export_dir}")

    found: list[str] = []
    for path in sorted(root.rglob("*")):
        if path.name == "MANIFEST.sha256":
            continue
        if path.is_symlink():
            raise BoundsValidationError(f"Symlink found in export directory: {path.name}")
        if path.is_file():
            rel_str = path.relative_to(root).as_posix()
            validate_relative_artifact_path(rel_str, max_depth=bounds.max_path_depth)
            found.append(rel_str)
            if len(found) > bounds.max_artifacts:
                raise BoundsValidationError(
                    f"Artifact count exceeds max_artifacts={bounds.max_artifacts}"
                )
    return found


def verify_export_manifest(
    export_dir: Path,
    manifest_path: Path,
    bounds: ExportBounds = ExportBounds(),
) -> list[ArtifactVerification]:
    expected_map = parse_manifest(manifest_path, bounds=bounds)
    disk_files = collect_disk_artifacts(export_dir, bounds=bounds)
    disk_set = set(disk_files)
    all_paths = sorted(set(expected_map.keys()) | disk_set)

    if len(all_paths) > bounds.max_artifacts:
        raise BoundsValidationError(
            f"Total artifact count ({len(all_paths)}) exceeds max_artifacts={bounds.max_artifacts}"
        )

    results: list[ArtifactVerification] = []
    for rel_path in all_paths:
        expected = expected_map.get(rel_path)
        if expected is None:
            file_path = resolve_within_root(export_dir, rel_path, max_depth=bounds.max_path_depth)
            actual, size_bytes = compute_sha256_bounded(file_path, max_bytes=bounds.max_file_bytes)
            results.append(
                ArtifactVerification(
                    rel_path=rel_path,
                    status="EXTRA",
                    expected_sha256=None,
                    actual_sha256=actual,
                    size_bytes=size_bytes,
                )
            )
            continue

        if rel_path not in disk_set:
            results.append(
                ArtifactVerification(
                    rel_path=rel_path,
                    status="MISSING",
                    expected_sha256=expected,
                    actual_sha256=None,
                    size_bytes=None,
                )
            )
            continue

        file_path = resolve_within_root(export_dir, rel_path, max_depth=bounds.max_path_depth)
        actual, size_bytes = compute_sha256_bounded(file_path, max_bytes=bounds.max_file_bytes)
        status = "MATCH" if actual == expected else "MISMATCH"
        results.append(
            ArtifactVerification(
                rel_path=rel_path,
                status=status,
                expected_sha256=expected,
                actual_sha256=actual,
                size_bytes=size_bytes,
            )
        )

    return results
