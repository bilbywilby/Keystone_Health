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


def run_cli(
    input_path: Path,
    out_dir: Path | None = None,
    output_format: str = "json",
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
        summary.append(report.to_dict())
        markdown_blocks.append(format_report_markdown(report))
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{report.case_id}_report.json").write_text(
                json.dumps(report.to_dict(), indent=2),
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
    args = parser.parse_args()

    if args.blackbox is not None:
        raw = json.loads(args.blackbox.read_text(encoding="utf-8"))
        case_id = str(raw.get("case_id", args.blackbox.stem)) if isinstance(raw, dict) else args.blackbox.stem
        doc_list = raw.get("documents", []) if isinstance(raw, dict) else raw
        report = reconstruct_timeline(case_id, parse_forensic_documents(doc_list))
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    if args.cli is not None:
        return run_cli(args.cli, args.out_dir, output_format=args.format)

    run_server(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
