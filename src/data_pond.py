#!/usr/bin/env python3
"""4-Zone Data Pond Engine for Keystone Health.

Zones:
1. ``intake``    - Raw or pre-tokenized intake claim staging.
2. ``sanitized`` - PII-scrubbed ClaimRecord JSONs (HMAC-SHA256 tokenized).
3. ``audit``     - Statutory AuditReport + ClaimsRegistrySchema JSONs.
4. ``export``    - Atomic RFC 8785 JSON chain, CSV, XLSX, and MANIFEST.sha256.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from src.claims_registry_exporter import (
    ExportBatchResult,
    canonicalize_json_bytes,
    export_bundle,
    write_atomic_bytes,
)
from src.or_engine import AuditReport, ClaimsRegistrySchema, OrEngine, schema_to_json_dict
from src.schema import ClaimRecord, PiiSanitizer


@dataclass(frozen=True, slots=True)
class DataPondZones:
    root: Path

    @property
    def intake(self) -> Path:
        return self.root / "intake"

    @property
    def sanitized(self) -> Path:
        return self.root / "sanitized"

    @property
    def audit(self) -> Path:
        return self.root / "audit"

    @property
    def export(self) -> Path:
        return self.root / "export"

    @property
    def scratch(self) -> Path:
        return self.root / "scratch"

    def ensure_dirs(self) -> None:
        for path in (self.intake, self.sanitized, self.audit, self.export, self.scratch):
            path.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True, slots=True)
class PondRunSummary:
    processed_count: int
    sanitized_files: tuple[Path, ...]
    audit_files: tuple[Path, ...]
    export_result: ExportBatchResult


def run_data_pond(
    input_files: Sequence[Path],
    *,
    data_root: Path = Path("data"),
    sanitizer: PiiSanitizer | None = None,
    as_of_date: date | None = None,
) -> PondRunSummary:
    """Execute the full 4-zone pipeline over a list of claim JSON inputs."""
    zones = DataPondZones(data_root)
    zones.ensure_dirs()

    active_sanitizer = sanitizer or PiiSanitizer.from_env()
    engine = OrEngine()

    sanitized_files: list[Path] = []
    audit_files: list[Path] = []
    audited_bundle: list[tuple[ClaimRecord, AuditReport, ClaimsRegistrySchema]] = []

    for src_path in sorted(input_files, key=lambda p: p.name):
        raw_bytes = src_path.read_bytes()
        payload = json.loads(raw_bytes.decode("utf-8"))

        # Zone 1: Intake staging
        intake_dest = zones.intake / src_path.name
        write_atomic_bytes(raw_bytes, intake_dest, zones.scratch)

        # Zone 2: PII-scrubbed ClaimRecord
        claim = ClaimRecord.from_dict(payload, active_sanitizer)
        sanitized_dest = zones.sanitized / f"{claim.claim_id}_sanitized.json"
        write_atomic_bytes(
            canonicalize_json_bytes(claim.to_dict()),
            sanitized_dest,
            zones.scratch,
        )
        sanitized_files.append(sanitized_dest)

        # Zone 3: Audit evaluation & ClaimsRegistrySchema mapping
        report = engine.audit_claim(claim, as_of_date=as_of_date)
        registry = engine.map_claim(claim, report)
        audit_dest = zones.audit / f"{claim.claim_id}_audit.json"
        audit_payload = {
            "claim_id": claim.claim_id,
            "audit": report.to_dict(),
            "registry": schema_to_json_dict(registry),
        }
        write_atomic_bytes(
            canonicalize_json_bytes(audit_payload),
            audit_dest,
            zones.scratch,
        )
        audit_files.append(audit_dest)
        audited_bundle.append((claim, report, registry))

    # Zone 4: Atomic export bundle + MANIFEST.sha256
    export_result = export_bundle(audited_bundle, zones.export, zones.scratch)
    return PondRunSummary(
        processed_count=len(audited_bundle),
        sanitized_files=tuple(sanitized_files),
        audit_files=tuple(audit_files),
        export_result=export_result,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.data_pond",
        description="Run the 4-zone Keystone Health data pond pipeline.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path("fixtures/claims"),
        help="Directory containing input claim JSON files.",
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=Path("data"),
        help="Root directory for the 4 data pond zones.",
    )
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=None,
        help="Override audit evaluation date (YYYY-MM-DD).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    inputs = sorted(args.input_dir.glob("*.json"))
    if not inputs:
        raise SystemExit(f"ERROR: no JSON files found in {args.input_dir}")

    summary = run_data_pond(
        inputs,
        data_root=args.data_root,
        as_of_date=args.as_of,
    )
    print(
        f"Processed {summary.processed_count} claims | "
        f"Manifest: {summary.export_result.manifest_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
