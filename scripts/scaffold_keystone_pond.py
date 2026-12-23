#!/usr/bin/env python3
"""Scaffold Keystone Data Pond zones, atomic writers, decimal scoring, and manifests."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import stat
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

ZONES = ("raw", "_quarantine", "curated_ledger", "public_pond", "manifests")
MANIFEST_REL = Path("manifests/MANIFEST.sha256")

PII_PATTERNS = (
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
)


def _reject_symlink(path: Path) -> None:
    if path.is_symlink():
        raise RuntimeError(f"Refusing symlink path: {path}")


def atomic_write_bytes(target: Path, data: bytes, mode: int = 0o600) -> None:
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    _reject_symlink(parent)
    os.chmod(parent, 0o700)
    _reject_symlink(target)

    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass
        raise


def atomic_write_text(target: Path, text: str, mode: int = 0o600) -> None:
    atomic_write_bytes(target, text.encode("utf-8"), mode=mode)


def hmac_pseudonymize(value: str, salt: bytes) -> str:
    normalized = unicodedata.normalize("NFKC", value).strip().encode("utf-8")
    digest = hmac.new(salt, normalized, hashlib.sha256).hexdigest()
    return f"hmac256:{digest[:24]}"


def scrub_text(text: str) -> str:
    norm = unicodedata.normalize("NFKC", text)
    for pattern in PII_PATTERNS:
        norm = pattern.sub("[REDACTED]", norm)
    return norm


def parse_decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not dec.is_finite():
        return None
    return dec


def variance_tier(billed: Decimal, benchmark: Decimal) -> tuple[str, str]:
    if benchmark <= Decimal("0"):
        return ("unscored", "0.00")
    ratio = (billed - benchmark) / benchmark
    pct = (ratio * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if ratio < Decimal("0.15"):
        tier = "pass"
    elif ratio <= Decimal("0.40"):
        tier = "potential_audit"
    else:
        tier = "critical_overcharge"
    return (tier, f"{pct:.2f}")


def scaffold_zones(root: Path) -> None:
    os.umask(0o077)
    root.mkdir(parents=True, exist_ok=True)
    _reject_symlink(root)
    os.chmod(root, 0o700)

    for zone in ZONES:
        zone_dir = root / zone
        zone_dir.mkdir(parents=True, exist_ok=True)
        _reject_symlink(zone_dir)
        os.chmod(zone_dir, 0o700)

    readme = (
        "# Keystone Data Pond\n\n"
        "Zones: `raw/`, `_quarantine/`, `curated_ledger/`, `public_pond/`, `manifests/`.\n"
        "Variance tiers measure pricing variance only; they do not adjudicate legal violations.\n"
    )
    atomic_write_text(root / "public_pond/README.md", readme)
    atomic_write_text(
        root / "manifests/CHANGELOG.md",
        "# Data Pond Changelog\n\n- Initial 5-zone scaffold created with `0700`/`0600` POSIX defaults.\n",
    )


def build_curated_and_marts(root: Path, salt: bytes) -> None:
    raw_dir = root / "raw"
    quarantine_dir = root / "_quarantine"
    ledger_dir = root / "curated_ledger"
    pond_dir = root / "public_pond"
    manifests_dir = root / "manifests"

    curated_records: list[dict[str, Any]] = []
    quarantine_records: list[dict[str, Any]] = []
    tier_counts = {"pass": 0, "potential_audit": 0, "critical_overcharge": 0, "unscored": 0}
    statute_counts: dict[str, int] = {}

    for src in sorted(raw_dir.glob("*.jsonl")):
        _reject_symlink(src)
        with src.open("r", encoding="utf-8") as handle:
            for line_no, raw_line in enumerate(handle, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if not isinstance(obj, dict):
                        raise ValueError("record must be JSON object")
                except Exception as exc:
                    quarantine_records.append(
                        {"source": src.name, "line": line_no, "reason": str(exc), "raw": scrub_text(line)}
                    )
                    continue

                billed = parse_decimal(obj.get("billed_amount"))
                benchmark = parse_decimal(obj.get("benchmark_amount"))
                if billed is None or benchmark is None:
                    quarantine_records.append(
                        {"source": src.name, "line": line_no, "reason": "invalid_decimal", "raw": scrub_text(line)}
                    )
                    continue

                tier, pct = variance_tier(billed, benchmark)
                tier_counts[tier] = tier_counts.get(tier, 0) + 1

                statute = str(obj.get("statute_ref", "UNSPECIFIED")).strip() or "UNSPECIFIED"
                statute_counts[statute] = statute_counts.get(statute, 0) + 1

                patient_ref = str(obj.get("patient_id", "unknown"))
                record_id = str(obj.get("claim_id", f"{src.stem}:{line_no}"))

                curated_records.append(
                    {
                        "record_hash_id": hmac_pseudonymize(record_id, salt),
                        "subject_pseudonym": hmac_pseudonymize(patient_ref, salt),
                        "statute_ref": statute,
                        "variance_pct": pct,
                        "variance_tier": tier,
                        "legal_adjudication_status": "unadjudicated_variance_only",
                        "notes": scrub_text(str(obj.get("notes", ""))),
                    }
                )

    ledger_lines = "\n".join(json.dumps(r, sort_keys=True) for r in curated_records)
    atomic_write_text(ledger_dir / "ledger.jsonl", (ledger_lines + "\n") if ledger_lines else "")

    if quarantine_records:
        q_lines = "\n".join(json.dumps(r, sort_keys=True) for r in quarantine_records)
        atomic_write_text(quarantine_dir / "quarantine.jsonl", q_lines + "\n")

    total_scored = sum(tier_counts.values())
    suppressed_small_cells = total_scored < 5
    variance_summary = {
        "total_records": total_scored,
        "small_cell_suppressed": suppressed_small_cells,
        "tier_counts": {} if suppressed_small_cells else tier_counts,
        "disclaimer": "Pricing variance bands do not constitute legal or statutory adjudication.",
    }
    atomic_write_text(pond_dir / "variance_summary.json", json.dumps(variance_summary, indent=2, sort_keys=True) + "\n")
    atomic_write_text(
        pond_dir / "statutory_counts.json",
        json.dumps(
            {
                "small_cell_suppressed": suppressed_small_cells,
                "counts": {} if suppressed_small_cells else dict(sorted(statute_counts.items())),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
    )

    prov_entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "curated_count": len(curated_records),
        "quarantined_count": len(quarantine_records),
        "small_cell_suppressed": suppressed_small_cells,
    }
    prov_path = manifests_dir / "provenance.jsonl"
    existing_prov = prov_path.read_text(encoding="utf-8") if prov_path.exists() else ""
    atomic_write_text(prov_path, existing_prov + json.dumps(prov_entry, sort_keys=True) + "\n")


def write_manifest(root: Path) -> Path:
    manifest_path = root / MANIFEST_REL
    entries: list[str] = []

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        _reject_symlink(path)
        rel = path.relative_to(root).as_posix()
        if rel == MANIFEST_REL.as_posix():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append(f"{digest}  {rel}")

    atomic_write_text(manifest_path, "\n".join(entries) + ("\n" if entries else ""))
    return manifest_path


def verify_manifest(root: Path) -> bool:
    manifest_path = root / MANIFEST_REL
    if not manifest_path.exists():
        return False
    _reject_symlink(manifest_path)

    expected: dict[str, str] = {}
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split("  ", 1)
        expected[rel] = digest

    actual: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        _reject_symlink(path)
        rel = path.relative_to(root).as_posix()
        if rel == MANIFEST_REL.as_posix():
            continue
        actual[rel] = hashlib.sha256(path.read_bytes()).hexdigest()

    return expected == actual


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold and verify Keystone Data Pond.")
    parser.add_argument("--root", required=True, type=Path, help="Target data pond directory")
    parser.add_argument("--salt-env", default="KEYSTONE_HMAC_SALT", help="Env var holding HMAC salt")
    parser.add_argument("--verify", action="store_true", help="Verify MANIFEST.sha256 after writing")
    args = parser.parse_args()

    salt_str = os.environ.get(args.salt_env, "")
    if not salt_str:
        salt = hashlib.sha256(f"ephemeral:{args.root.resolve()}".encode("utf-8")).digest()
    else:
        salt = salt_str.encode("utf-8")

    scaffold_zones(args.root)
    build_curated_and_marts(args.root, salt)
    manifest = write_manifest(args.root)

    if args.verify and not verify_manifest(args.root):
        print(f"Manifest verification failed: {manifest}", file=sys.stderr)
        return 1

    print(f"Scaffolded and manifested: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
