"""Zero-dependency Python stdlib builder for MANIFEST.sha256 and packet_manifest.json."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ExhibitSpec:
    exhibit_id: str
    relpath: str
    role: str
    redaction_state: str = "verified_snapshot"


def _atomic_write_bytes(target_path: Path, payload: bytes, mode: int = 0o600) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, target_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _normalize_relpath(relpath: str) -> str:
    cleaned = relpath.strip().lstrip("./")
    parts = Path(cleaned).parts
    if not parts or ".." in parts or cleaned.startswith("/"):
        raise ValueError(f"Unsafe relative path: {relpath!r}")
    return "/".join(parts)


def _sha256_regular_file(packet_dir: Path, relpath: str) -> tuple[str, int]:
    norm = _normalize_relpath(relpath)
    target = packet_dir / norm
    if target.is_symlink() or not target.is_file():
        raise ValueError(f"Exhibit must be a regular non-symlink file: {norm}")
    digest = hashlib.sha256()
    size = 0
    with target.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def build_packet_manifests(
    packet_dir: Path,
    packet_id: str,
    exhibits: list[ExhibitSpec] | None = None,
    *,
    extra_relpaths: list[str] | None = None,
) -> dict[str, Any]:
    """Build byte-sorted MANIFEST.sha256 and packet_manifest.json after line_items.jsonl."""
    root_dir = packet_dir.resolve()
    spec_list = exhibits or []
    exhibit_by_path: dict[str, ExhibitSpec] = {}
    for spec in spec_list:
        norm = _normalize_relpath(spec.relpath)
        if norm in exhibit_by_path:
            raise ValueError(f"Duplicate exhibit relpath: {norm}")
        exhibit_by_path[norm] = ExhibitSpec(
            exhibit_id=spec.exhibit_id,
            relpath=norm,
            role=spec.role,
            redaction_state=spec.redaction_state,
        )

    candidate_relpaths = set(exhibit_by_path.keys())
    for default_rel in ("line_items.jsonl", "dispute_summary.json"):
        if (root_dir / default_rel).exists():
            candidate_relpaths.add(default_rel)
    for rel in extra_relpaths or []:
        candidate_relpaths.add(_normalize_relpath(rel))

    reserved = {"MANIFEST.sha256", "packet_manifest.json"}
    hashed_relpaths = sorted(
        (rel for rel in candidate_relpaths if rel not in reserved),
        key=lambda p: p.encode("utf-8"),
    )
    if "line_items.jsonl" not in hashed_relpaths:
        raise FileNotFoundError(f"Missing required line_items.jsonl in {root_dir}")

    hashes: dict[str, tuple[str, int]] = {}
    manifest_lines: list[str] = []
    for rel in hashed_relpaths:
        digest, size = _sha256_regular_file(root_dir, rel)
        hashes[rel] = (digest, size)
        manifest_lines.append(f"{digest}  {rel}")

    manifest_bytes = ("\n".join(manifest_lines) + ("\n" if manifest_lines else "")).encode("utf-8")
    _atomic_write_bytes(root_dir / "MANIFEST.sha256", manifest_bytes, mode=0o600)

    root_payload = "\n".join(f"{rel}:{hashes[rel][0]}" for rel in hashed_relpaths).encode("utf-8")
    packet_root_sha256 = f"sha256:{hashlib.sha256(root_payload).hexdigest()}"

    exhibit_entries = []
    for rel in sorted(exhibit_by_path.keys(), key=lambda p: p.encode("utf-8")):
        spec = exhibit_by_path[rel]
        digest, size = hashes[rel]
        exhibit_entries.append(
            {
                "exhibit_id": spec.exhibit_id,
                "path": rel,
                "role": spec.role,
                "sha256": digest,
                "size_bytes": size,
                "redaction_state": spec.redaction_state,
            }
        )

    packet_manifest = {
        "schema_version": "keystone.exhibit_manifest.v1",
        "packet_id": packet_id,
        "hash_algorithm": "sha256",
        "canonical_sort": "LC_ALL=C",
        "tracked_files": [
            {"path": rel, "sha256": hashes[rel][0], "size_bytes": hashes[rel][1]}
            for rel in hashed_relpaths
        ],
        "exhibits": exhibit_entries,
        "packet_root_sha256": packet_root_sha256,
    }

    meta_bytes = (
        json.dumps(packet_manifest, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    _atomic_write_bytes(root_dir / "packet_manifest.json", meta_bytes, mode=0o600)
    return packet_manifest
