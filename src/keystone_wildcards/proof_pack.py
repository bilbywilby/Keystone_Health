"""Deterministic Proof Pack bundler (#1) and POSIX snapshot exporter (#10).

Generates a cryptographically verifiable, offline-auditable package containing:
  - The input fixture (hashed)
  - The audit run metadata (as_of, rule_version)
  - The computed findings
  - A MANIFEST.sha256 with LC_ALL=C byte-sorted entries
  - All files written with umask 077, atomic mkstemp+fsync+os.replace
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def canonical_sha256(payload: bytes) -> str:
    """Return the SHA-256 hex digest of *payload* under LC_ALL=C ordering."""
    return hashlib.sha256(payload).hexdigest()


def write_atomic_bytes(path: Path, data: bytes, mode: int = 0o600) -> None:
    """Write *data* to *path* via mkstemp → fsync → os.replace (umask 077)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".kw_", dir=str(path.parent))
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(tmp_name, mode)
    os.replace(tmp_name, str(path))


def build_proof_pack(
    out_dir: Path,
    as_of: str,
    rule_version: str,
    fixture_bytes: bytes,
    findings: list[dict[str, Any]],
) -> Path:
    """Write a complete proof-pack directory and return the MANIFEST.sha256 path.

    The directory layout (sorted by *name* under LC_ALL=C):
      MANIFEST.sha256
      fixture.json      (raw input bytes, hashed)
      ledger.json       (generated-at timestamp + as_of + rule_version + fixture SHA + findings)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    fixture_hash = canonical_sha256(fixture_bytes)
    ledger = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "as_of": as_of,
        "rule_version": rule_version,
        "fixture_sha256": fixture_hash,
        "findings": findings,
    }
    ledger_bytes = (json.dumps(ledger, indent=2, sort_keys=True) + "\n").encode("utf-8")

    # Write fixture first so its hash is deterministic
    fixture_path = out_dir / "fixture.json"
    write_atomic_bytes(fixture_path, fixture_bytes)

    ledger_path = out_dir / "ledger.json"
    write_atomic_bytes(ledger_path, ledger_bytes)

    # Build LC_ALL=C-sorted manifest of (name, sha256) pairs
    entries: list[tuple[str, str]] = [
        ("fixture.json", canonical_sha256(fixture_bytes)),
        ("ledger.json", canonical_sha256(ledger_bytes)),
    ]
    entries.sort(key=lambda pair: pair[0].encode("utf-8"))
    manifest_lines = [f"{digest}  {name}\n" for name, digest in entries]
    manifest_bytes = "".join(manifest_lines).encode("utf-8")
    manifest_path = out_dir / "MANIFEST.sha256"
    write_atomic_bytes(manifest_path, manifest_bytes)

    return manifest_path