from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class BoundsValidationError(ValueError):
    """Raised when inputs violate configured size, count, depth, or path rules."""


@dataclass(frozen=True)
class ExportBounds:
    max_artifacts: int = 256
    max_file_bytes: int = 2 * 1024 * 1024
    max_preview_lines: int = 50
    max_line_chars: int = 512
    max_path_depth: int = 6
    max_manifest_bytes: int = 512 * 1024


def validate_relative_artifact_path(rel_path: str, max_depth: int) -> Path:
    if not rel_path or "\x00" in rel_path:
        raise BoundsValidationError("Artifact path is empty or contains NUL bytes.")

    for ch in rel_path:
        if ord(ch) < 32 or ord(ch) == 127:
            raise BoundsValidationError("Artifact path contains control characters.")

    normalized = rel_path.replace("\\", "/")
    if normalized.startswith("/") or normalized.startswith("~"):
        raise BoundsValidationError(f"Absolute or home-prefixed path rejected: {rel_path}")

    parts = [p for p in normalized.split("/") if p not in ("", ".")]
    if not parts:
        raise BoundsValidationError(f"Artifact path resolves to root: {rel_path}")
    if any(p == ".." for p in parts):
        raise BoundsValidationError(f"Parent traversal rejected in path: {rel_path}")
    if len(parts) > max_depth:
        raise BoundsValidationError(
            f"Path depth {len(parts)} exceeds max_path_depth={max_depth}: {rel_path}"
        )

    return Path(*parts)


def resolve_within_root(root_dir: Path, rel_path: str, max_depth: int) -> Path:
    root_resolved = root_dir.resolve()
    rel_safe = validate_relative_artifact_path(rel_path, max_depth=max_depth)
    candidate = root_resolved / rel_safe

    if candidate.is_symlink():
        raise BoundsValidationError(f"Symlink artifact rejected: {rel_path}")

    resolved = candidate.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise BoundsValidationError(f"Resolved path escapes root: {rel_path}") from exc

    return resolved
