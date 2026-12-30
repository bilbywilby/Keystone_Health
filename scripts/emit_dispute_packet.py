#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from med_audit.dispute_packet import (  # noqa: E402
    compile_from_audit_report,
    write_dispute_packet_jsonl,
    write_dispute_packet_bundle,
)
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Emit a validated dispute_packet.jsonl from an audit report JSON or GFE/835 inputs")
    p.add_argument("report_json", type=Path, nargs="?", default=None, help="Audit report JSON (engine output). Optional when --gfe-csv/--835-file provided.")
    p.add_argument("--out", type=Path, default=None, help="Output .jsonl path")
    p.add_argument("--bundle-dir", type=Path, default=None, help="Output bundle directory (dispute_packet.jsonl, cover_letter.md, ledger_slice.jsonl, MANIFEST.sha256)")
    p.add_argument("--coverage-context", choices=["SELF_PAY_CASH", "OUT_OF_NETWORK_NSA", "UNKNOWN"], default="SELF_PAY_CASH")
    p.add_argument("--patient-id", default="", help="Patient/account identifier to HMAC (not emitted raw)")
    p.add_argument("--claim-id", default="", help="Claim identifier to HMAC (defaults to report case_id)")
    p.add_argument("--salt-env", default="PA_AUDIT_SALT", help="Env var containing HMAC salt")
    p.add_argument("--created-utc", default="2026-01-01T00:00:00Z")
    p.add_argument("--gfe-csv", type=Path, default=None, help="GFE CSV (estimate lines)")
    p.add_argument("--835-file", type=Path, default=None, help="X12 835 EDI file (claim/CAS lines)")
    p.add_argument("--rating-area", default="RA1", help="Rating area for GFE/835 mode (default RA1)")
    p.add_argument("--service-date", "--dos", dest="service_date", default="", help="Service date (YYYY-MM-DD or YYYYMMDD)")
    p.add_argument("--ncci-db", type=Path, default=None, help="Optional local CMS NCCI PTP SQLite DB (enables pairwise bundling/modifier checks)")
    p.add_argument("--ncci-setting", choices=["practitioner", "hospital"], default="practitioner", help="NCCI PTP setting (practitioner or hospital/outpatient)")
    p.add_argument("--sign-manifest-env", default="", help="Env var name holding hex Ed25519 seed for MANIFEST signing (seed value is never printed)")
    p.add_argument("--signing-key-id", default="", help="Optional key_id metadata written into signature sidecar (for rotation/pin checks)")
    args = p.parse_args(argv)

    salt_val = os.environ.get(args.salt_env, "")
    salt = salt_val.encode("utf-8") if salt_val else b"keystone-local-default-salt"

    if args.gfe_csv or args.__dict__.get("835_file"):
        from med_audit.gfe_adapters import parse_835_claim_records, parse_estimate_csv
        from med_audit.gfe_variance import compute_gfe_variance
        from med_audit.dispute_packet import DisputeLineInput, build_line_gfe_metadata, cas_adjustments_to_dicts, compile_dispute_packet
        estimates = parse_estimate_csv(args.gfe_csv) if args.gfe_csv else []
        edi_text = args.__dict__["835_file"].read_text(encoding="utf-8", errors="replace") if args.__dict__.get("835_file") else ""
        recs = parse_835_claim_records(edi_text) if edi_text else []
        claim_lines = [r.line for r in recs]
        report = compute_gfe_variance(estimates, claim_lines)
        line_inputs = []
        for i, rec in enumerate(recs, start=1):
            lv = next((l for l in report.lines if l.code == rec.line.code and l.provider_npi == rec.line.provider_npi and l.status.value != "MATCHED"), None)
            if lv is None:
                lv = next((l for l in report.lines if l.code == rec.line.code and l.provider_npi == rec.line.provider_npi), None)
            gfe_meta = build_line_gfe_metadata(report.to_dict(), lv.to_dict()) if lv else None
            cas = cas_adjustments_to_dicts(rec.cas_adjustments)
            billed = rec.line.billed_amount
            expected = lv.gfe_amount if lv else Decimal("0.00")
            over = (billed - expected).quantize(Decimal("0.01")) if expected > Decimal("0.00") else Decimal("0.00")
            if over < Decimal("0.00"):
                over = Decimal("0.00")
            variance_pct = ((over / expected) * Decimal("100")).quantize(Decimal("0.01")) if expected > Decimal("0.00") else Decimal("0.00")
            if expected <= Decimal("0.00"):
                verdict = "REVIEW"
            elif over > Decimal("0.00") and variance_pct >= Decimal("25.00"):
                verdict = "CRITICAL_OVERCHARGE"
            elif over > Decimal("0.00"):
                verdict = "POTENTIAL_AUDIT"
            else:
                verdict = "PASS"
            line_inputs.append(DisputeLineInput(
                line_seq=i, cpt=rec.line.code, billed_amount=str(billed),
                fmv_facility_amount=str(expected) if expected > Decimal("0.00") else None,
                ceiling_amount=str((expected * Decimal("1.10")).quantize(Decimal("0.01"))) if expected > Decimal("0.00") else None,
                overcharge_delta=str(over),
                variance_pct=variance_pct,
                verdict=verdict,
                modifiers=rec.line.modifiers, gfe_variance=gfe_meta, cas_adjustments=cas,
            ))
        if not line_inputs and estimates:
            # estimate-only mode: emit no-claim lines
            pass
        patient_id = args.patient_id or "unknown-patient"
        claim_id = args.claim_id or "835-gfe-packet"
        ncci_summary = {"enabled": False, "bundled_pair_count": 0, "bypassed_pair_count": 0, "unresolved_bundled_count": 0, "override_modifiers_present": []}
        if args.ncci_db:
            from med_audit.dispute_packet import evaluate_line_ncci_bundles
            eval_lines = [{"cpt": li.cpt, "modifiers": list(li.modifiers), "dos": args.service_date} for li in line_inputs]
            annotated, ncci_summary = evaluate_line_ncci_bundles(eval_lines, args.ncci_db, setting=args.ncci_setting, default_dos=args.service_date)
            rebuilt = []
            for li, ann in zip(line_inputs, annotated):
                flags = tuple(ann.get("ncci_bundles") or ())
                rebuilt.append(DisputeLineInput(
                    line_seq=li.line_seq, cpt=li.cpt, billed_amount=li.billed_amount,
                    posted_cash_price=li.posted_cash_price, fmv_facility_amount=li.fmv_facility_amount,
                    ceiling_amount=li.ceiling_amount, overcharge_delta=li.overcharge_delta,
                    variance_pct=li.variance_pct, verdict=li.verdict, pos=li.pos,
                    is_facility=li.is_facility, units=li.units, modifiers=li.modifiers,
                    ceiling_anchor=li.ceiling_anchor, ncci=li.ncci, ncci_flags=flags,
                    gfe_variance=li.gfe_variance, cas_adjustments=li.cas_adjustments,
                    statutory_hooks=li.statutory_hooks, dispute_action=li.dispute_action,
                    parser_warnings=li.parser_warnings,
                ))
            line_inputs = rebuilt

        gfe_drift_summary = None
        if estimates or claim_lines:
            from med_audit.gfe_drift_audit import compute_gfe_drift
            gfe_lines = [(x.code, int((x.expected_amount * 100).to_integral_value())) for x in estimates]
            billed_lines = [(x.code, int((x.billed_amount * 100).to_integral_value())) for x in claim_lines]
            drifts = compute_gfe_drift(gfe_lines, billed_lines)
            gfe_drift_summary = {
                "line_count": len(drifts),
                "over_gfe_count": sum(1 for d in drifts if d.status == "OVER_GFE"),
                "under_gfe_count": sum(1 for d in drifts if d.status == "UNDER_GFE"),
                "unestimated_count": sum(1 for d in drifts if d.status == "UNESTIMATED"),
                "unbilled_count": sum(1 for d in drifts if d.status == "UNBILLED"),
                "total_delta_cents": sum(d.delta_cents for d in drifts),
            }

        records = compile_dispute_packet(
            packet_id=f"pkt_{claim_id}",
            created_utc=args.created_utc,
            salt=salt,
            patient_id=patient_id,
            claim_id=claim_id,
            rating_area=args.rating_area,
            service_date=args.service_date,
            coverage_context=args.coverage_context,
            baseline_hashes={"pfs_sha256":"sha256:"+"0"*64,"ncci_sha256":"sha256:"+"0"*64,"cash_table_sha256":"sha256:"+"0"*64},
            lines=line_inputs,
            ncci_summary=ncci_summary,
            gfe_drift_summary=gfe_drift_summary,
        )
    else:
        if args.report_json is None:
            raise SystemExit("report_json is required unless --gfe-csv/--835-file is provided")
        report = json.loads(args.report_json.read_text(encoding="utf-8"))
        if isinstance(report, list):
            report = report[0] if report else {}
        if not isinstance(report, dict):
            raise SystemExit("report JSON must be an object or list containing an object")
        patient_id = args.patient_id or str(report.get("case_id") or "unknown-patient")
        claim_id = args.claim_id or str(report.get("case_id") or "unknown-claim")
        records = compile_from_audit_report(
            report, created_utc=args.created_utc, salt=salt,
            patient_id=patient_id, claim_id=claim_id, coverage_context=args.coverage_context,
            service_date=args.service_date,
            ncci_db_path=args.ncci_db,
            ncci_setting=args.ncci_setting,
        )
    out_path = args.out
    bundle = None
    if args.bundle_dir:
        seed_hex = None
        if args.sign_manifest_env:
            raw = os.environ.get(args.sign_manifest_env)
            if raw is None or not raw.strip():
                raise SystemExit("signing seed env var is missing or empty")
            from med_audit.dispute_packet import _normalize_signing_seed_hex
            try:
                seed_hex = _normalize_signing_seed_hex(raw)
            except ValueError as exc:
                raise SystemExit(str(exc))
            if not seed_hex:
                raise SystemExit("signing seed env var is missing or empty")
        bundle = write_dispute_packet_bundle(str(args.bundle_dir), records, signing_seed_hex=seed_hex, signing_key_id=(args.signing_key_id or None))
        out_path = out_path or (args.bundle_dir / "dispute_packet.jsonl")
    if out_path:
        write_dispute_packet_jsonl(str(out_path), records)
    if not out_path and not args.bundle_dir:
        raise SystemExit("either --out or --bundle-dir is required")
    vr = validate_jsonl_lines([json.dumps(r, separators=(",", ":")) for r in records])
    manifest_signed = bool(args.sign_manifest_env and args.bundle_dir)
    result = {"ok": vr.ok, "out": str(out_path) if out_path else None, "bundle_dir": str(args.bundle_dir) if args.bundle_dir else None, "manifest_signed": manifest_signed, "errors": [e.code for e in vr.errors]}
    print(json.dumps(result, indent=2))
    return 0 if vr.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
