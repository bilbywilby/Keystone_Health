#!/usr/bin/env python3
"""Zero-dependency CLI entrypoint to build and seal a self-pay dispute packet in one pass."""

from __future__ import annotations

import argparse
import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

# allow running as `python3 scripts/build_dispute_packet.py` or from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dispute_line_evaluator import EvaluationPolicy, write_line_items_jsonl
from dispute_summary_writer import (
    JurisdictionContext,
    ProviderContext,
    write_dispute_summary_json,
)
from packet_manifest_builder import ExhibitSpec, build_packet_manifests


def _load_json(path: Path) -> Any:
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError(f"Missing regular input file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_exhibits(raw_exhibits: list[dict[str, Any]]) -> list[ExhibitSpec]:
    specs: list[ExhibitSpec] = []
    for item in raw_exhibits:
        specs.append(
            ExhibitSpec(
                exhibit_id=str(item["exhibit_id"]),
                relpath=str(item["relpath"]),
                role=str(item["role"]),
                redaction_state=str(item.get("redaction_state", "verified_snapshot")),
            )
        )
    return specs


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build_dispute_packet",
        description="Evaluate line items, write dispute_summary.json, and seal MANIFEST.sha256.",
    )
    parser.add_argument("--packet-id", required=True, help="Packet identifier (e.g., dsp_2026_pa_ra1_0001)")
    parser.add_argument("--packet-dir", required=True, type=Path, help="Output packet directory")
    parser.add_argument("--lines-json", required=True, type=Path, help="Input JSON list of raw line items")
    parser.add_argument("--created-at-utc", required=True, help="ISO-8601 UTC timestamp")
    parser.add_argument("--ledger-prev-hash", required=True, help="Previous hash-chained ledger digest")

    parser.add_argument("--npi-type2", required=True, help="Billing facility Type 2 NPI")
    parser.add_argument("--facility-token", required=True, help="HMAC/redacted facility identifier")
    parser.add_argument("--service-start", required=True, help="Service start date (YYYY-MM-DD)")
    parser.add_argument("--service-end", required=True, help="Service end date (YYYY-MM-DD)")

    parser.add_argument("--state", default="PA", help="Jurisdiction state code (default: PA)")
    parser.add_argument("--rating-area", default="RA1", help="PA/ACA rating area (default: RA1)")
    parser.add_argument("--county-fips", default="42077", help="5-digit county FIPS (default: 42077)")

    parser.add_argument("--gfe-total-usd", default=None, help="Optional GFE total USD string")
    parser.add_argument("--gfe-json", type=Path, default=None, help="Optional JSON array of GFE line items for per-provider PPDR detail")
    parser.add_argument("--mrf-json", type=Path, default=None, help="Optional MRF snapshot JSON/CSV metadata source (records provenance hash/count; does not alter line math)")
    parser.add_argument("--initial-bill-date", default=None, help="Optional initial bill date (YYYY-MM-DD) for PPDR window")
    parser.add_argument("--evaluation-date", default=None, help="Optional evaluation/as-of date (YYYY-MM-DD) for PPDR window")
    parser.add_argument("--target-offer-usd", default=None, help="Optional target settlement offer USD string")
    parser.add_argument("--variance-multiplier", default="1.10", help="MRF variance multiplier (default: 1.10)")
    parser.add_argument("--ppdr-threshold-usd", default="400.00", help="GFE PPDR threshold (default: 400.00)")
    parser.add_argument("--gfe-window-days", type=int, default=120, help="GFE filing window in days")
    parser.add_argument("--no-fap-check", action="store_true", help="Disable 501(r)/FAP check flag")

    parser.add_argument(
        "--exhibits-json",
        type=Path,
        default=None,
        help="Optional JSON list of exhibit descriptors ({exhibit_id, relpath, role, redaction_state})",
    )
    parser.add_argument(
        "--extra-relpath",
        action="append",
        default=[],
        help="Additional relative file path inside packet-dir to include in MANIFEST.sha256",
    )
    parser.add_argument(
        "--summary-json-out",
        type=Path,
        default=None,
        help="Optional path to write compact CLI result JSON (default: stdout)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    os.umask(0o077)
    args = build_arg_parser().parse_args(argv)

    packet_dir: Path = args.packet_dir
    raw_lines = _load_json(args.lines_json)
    if not isinstance(raw_lines, list):
        raise ValueError("--lines-json must contain a JSON array of line-item objects")

    exhibits: list[ExhibitSpec] = []
    if args.exhibits_json is not None:
        raw_exhibits = _load_json(args.exhibits_json)
        if not isinstance(raw_exhibits, list):
            raise ValueError("--exhibits-json must contain a JSON array")
        exhibits = _parse_exhibits(raw_exhibits)

    policy = EvaluationPolicy(
        variance_multiplier=Decimal(str(args.variance_multiplier)),
        ppdr_threshold_usd=Decimal(str(args.ppdr_threshold_usd)),
        gfe_filing_window_days=int(args.gfe_window_days),
    )

    line_items_path = packet_dir / "line_items.jsonl"
    line_summary = write_line_items_jsonl(
        output_path=line_items_path,
        packet_id=args.packet_id,
        raw_lines=raw_lines,
        gfe_total_usd=args.gfe_total_usd,
        policy=policy,
    )

    summary_path = packet_dir / "dispute_summary.json"
    gfe_ppdr_detail = None
    if args.gfe_json is not None:
        gfe_items = _load_json(args.gfe_json)
        if not isinstance(gfe_items, list):
            raise ValueError("--gfe-json must contain a JSON array")
        from gfe_ppdr_threshold import evaluate_gfe_ppdr_threshold
        gfe_ppdr_detail = evaluate_gfe_ppdr_threshold(
            claim_lines=raw_lines,
            gfe_items=gfe_items,
            initial_bill_date=args.initial_bill_date,
            evaluation_date=args.evaluation_date or args.created_at_utc[:10],
        )
        # keep summary totals consistent with per-provider detail
        line_summary = dict(line_summary)
        line_summary["gfe_ppdr_eligible"] = bool(gfe_ppdr_detail.get("ppdr_eligible"))
        line_summary["gfe_total_usd"] = f"{Decimal(int(gfe_ppdr_detail.get('gfe_expected_cents', 0))) / Decimal(100):.2f}"
        line_summary["gfe_variance_usd"] = f"{Decimal(int(gfe_ppdr_detail.get('delta_cents', 0))) / Decimal(100):.2f}"

    mrf_provenance = None
    if args.mrf_json is not None:
        mrf_raw = args.mrf_json.read_bytes()
        mrf_sha = __import__("hashlib").sha256(mrf_raw).hexdigest()
        try:
            mrf_obj = json.loads(mrf_raw.decode("utf-8"))
        except Exception as e:
            raise ValueError(f"--mrf-json invalid JSON: {e}") from e
        if isinstance(mrf_obj, list):
            mrf_rows = mrf_obj
        elif isinstance(mrf_obj, dict):
            mrf_rows = None
            for k in ("rows", "items", "records", "in_network", "out_of_network"):
                if k in mrf_obj and isinstance(mrf_obj[k], list):
                    mrf_rows = mrf_obj[k]
                    break
            if mrf_rows is None:
                raise ValueError("--mrf-json object must contain a rows/items/records list")
        else:
            raise ValueError("--mrf-json must contain a JSON array/object")
        mrf_provenance = {
            "source_path": str(args.mrf_json),
            "snapshot_sha256": mrf_sha,
            "row_count": len(mrf_rows),
        }

    summary_doc = write_dispute_summary_json(
        output_path=summary_path,
        packet_id=args.packet_id,
        created_at_utc=args.created_at_utc,
        ledger_prev_event_hash=args.ledger_prev_hash,
        line_summary=line_summary,
        jurisdiction=JurisdictionContext(
            state=args.state,
            rating_area=args.rating_area,
            county_fips=args.county_fips,
        ),
        provider=ProviderContext(
            billing_npi_type2=args.npi_type2,
            facility_name_token=args.facility_token,
            service_date_start=args.service_start,
            service_date_end=args.service_end,
        ),
        target_settlement_offer_usd=args.target_offer_usd,
        fap_501r_check_required=not args.no_fap_check,
        gfe_ppdr_detail=gfe_ppdr_detail,
        mrf_provenance=mrf_provenance,
    )

    packet_manifest = build_packet_manifests(
        packet_dir=packet_dir,
        packet_id=args.packet_id,
        exhibits=exhibits,
        extra_relpaths=list(args.extra_relpath),
    )

    result = {
        "packet_id": args.packet_id,
        "packet_dir": str(packet_dir.resolve()),
        "line_count": line_summary["line_count"],
        "flagged_line_count": line_summary["flagged_line_count"],
        "gfe_ppdr_eligible": summary_doc["totals_usd"]["gfe_ppdr_eligible"],
        "packet_root_sha256": packet_manifest["packet_root_sha256"],
        "manifest_path": str((packet_dir / "MANIFEST.sha256").resolve()),
        "packet_manifest_path": str((packet_dir / "packet_manifest.json").resolve()),
    }
    if gfe_ppdr_detail is not None:
        result["gfe_ppdr_detail"] = gfe_ppdr_detail
    if mrf_provenance is not None:
        result["mrf_provenance"] = mrf_provenance
    encoded = json.dumps(result, sort_keys=True) + "\n"
    if args.summary_json_out is not None:
        args.summary_json_out.parent.mkdir(parents=True, exist_ok=True)
        args.summary_json_out.write_text(encoded, encoding="utf-8")
        os.chmod(args.summary_json_out, 0o600)
    else:
        sys.stdout.write(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
