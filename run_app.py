#!/usr/bin/env python3
"""Entry point for the Medical Debt Forensic Audit Web App & CLI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.blackbox import parse_forensic_documents, reconstruct_timeline
from med_audit.engine import ForensicAuditEngine, format_report_markdown
from med_audit.intake import parse_csv_claims, parse_json_claims
from med_audit.web.server import run_server
from med_audit.dispute_packet import compile_from_audit_report, write_dispute_packet_jsonl, write_dispute_packet_bundle


def run_cli(
    input_path: Path,
    out_dir: Path | None = None,
    output_format: str = "json",
    emit_dispute_packet: bool = False,
    coverage_context: str = "SELF_PAY_CASH",
    packet_salt: bytes | None = None,
) -> int:
    """Run forensic audit on a JSON or CSV claim file from the command line."""
    content = input_path.read_text(encoding="utf-8")
    if input_path.suffix.lower() == ".csv":
        claims = parse_csv_claims(content)
    else:
        claims = parse_json_claims(content)

    engine = ForensicAuditEngine()
    summary = []
    markdown_blocks = []
    for raw in claims:
        report, letters = engine.generate_letters(raw)
        report_dict = report.to_dict()
        summary.append(report_dict)
        markdown_blocks.append(format_report_markdown(report))
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{report.case_id}_report.json").write_text(
                json.dumps(report_dict, indent=2),
                encoding="utf-8",
            )
            (out_dir / f"{report.case_id}_summary.md").write_text(
                format_report_markdown(report),
                encoding="utf-8",
            )
            for letter in letters:
                tid = letter["template_id"]
                (out_dir / f"{report.case_id}_template_{tid}.md").write_text(
                    letter["markdown"],
                    encoding="utf-8",
                )
            if emit_dispute_packet:
                salt = packet_salt or b"keystone-local-default-salt"
                records = compile_from_audit_report(
                    report_dict,
                    created_utc=str(report.audit_date) + "T00:00:00Z",
                    salt=salt,
                    patient_id=report.case_id,
                    claim_id=report.case_id,
                    coverage_context=coverage_context,
                )
                bundle_dir = out_dir / f"{report.case_id}_dispute_packet_bundle"
                write_dispute_packet_jsonl(str(out_dir / f"{report.case_id}_dispute_packet.jsonl"), records)
                write_dispute_packet_bundle(str(bundle_dir), records)

    if output_format == "markdown":
        print("\n---\n".join(markdown_blocks))
    else:
        print(json.dumps(summary, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Medical Debt Audit and Regulatory Framework Automation"
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port (default: 8765)")
    parser.add_argument(
        "--cli",
        type=Path,
        default=None,
        help="Run headless audit on a .json or .csv claim file instead of starting the web server",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Optional output directory for CLI reports and generated dispute letters",
    )
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="json",
        help="CLI output format (default: json)",
    )
    parser.add_argument(
        "--blackbox",
        type=Path,
        default=None,
        help="Run Project BLACKBOX timeline/contradiction reconstruction on a JSON document list",
    )
    parser.add_argument(
        "--emit-dispute-packet",
        action="store_true",
        help="When used with --cli, also emit a HMAC-scrubbed dispute_packet.jsonl per case to --out-dir",
    )
    parser.add_argument(
        "--coverage-context",
        choices=["SELF_PAY_CASH", "OUT_OF_NETWORK_NSA", "UNKNOWN"],
        default="SELF_PAY_CASH",
        help="Coverage context for dispute packet generation (default: SELF_PAY_CASH)",
    )
    parser.add_argument(
        "--packet-salt-env",
        default="",
        help="Environment variable name holding dispute-packet HMAC salt (optional; local default used if unset)",
    )
    args = parser.parse_args()

    if args.blackbox is not None:
        raw = json.loads(args.blackbox.read_text(encoding="utf-8"))
        case_id = str(raw.get("case_id", args.blackbox.stem)) if isinstance(raw, dict) else args.blackbox.stem
        doc_list = raw.get("documents", []) if isinstance(raw, dict) else raw
        report = reconstruct_timeline(case_id, parse_forensic_documents(doc_list))
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    if args.cli is not None:
        import os
        salt = None
        if args.packet_salt_env:
            v = os.environ.get(args.packet_salt_env)
            if v:
                salt = v.encode("utf-8")
        return run_cli(
            args.cli,
            args.out_dir,
            output_format=args.format,
            emit_dispute_packet=args.emit_dispute_packet,
            coverage_context=args.coverage_context,
            packet_salt=salt,
        )

    run_server(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
