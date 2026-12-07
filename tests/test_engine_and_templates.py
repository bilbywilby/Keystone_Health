"""End-to-end tests for ForensicAuditEngine and Dispute Letter Templates."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.engine import ForensicAuditEngine, format_report_markdown
from med_audit.intake import parse_json_claims
from med_audit.templates import render_letter


class TestEngineAndTemplates(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = ForensicAuditEngine()
        raw_json = (ROOT_DIR / "data" / "sample_cases.json").read_text(encoding="utf-8")
        self.samples = parse_json_claims(raw_json)

    def test_sample_cases_route_to_expected_templates(self) -> None:
        expected_primary = {
            "PA-FDCPA-001": "A-1",
            "PA-SOL-002": "B",
            "PA-FCEUA-003": "A-2",
            "NSA-BAL-004": "C",
            "IRS-501R-005": "D",
        }
        for claim in self.samples:
            report, letters = self.engine.generate_letters(claim)
            self.assertIn(expected_primary[claim.case_id], report.recommended_templates)
            self.assertTrue(len(letters) >= 1)
            self.assertIn(report.risk_band, {"CRITICAL", "HIGH", "MEDIUM", "LOW"})

            # Verify raw patient name never leaks into the sanitized audit report dict
            report_str = str(report.to_dict())
            if claim.patient_name:
                self.assertNotIn(claim.patient_name, report_str)

    def test_all_five_templates_render_markdown_text_and_html(self) -> None:
        claim = self.samples[0]
        report, identity = self.engine.audit(claim)
        for tid in ("A-1", "A-2", "B", "C", "D", "E"):
            rendered = render_letter(tid, claim, identity, report)
            self.assertEqual(rendered["template_id"], tid)
            self.assertIn(claim.patient_name, rendered["text"])
            self.assertIn("<!doctype html>", rendered["html"].lower())
            self.assertIn("**", rendered["markdown"])
            self.assertNotIn("**", rendered["text"])

    def test_markdown_cli_summary_formatting(self) -> None:
        report, _ = self.engine.audit(self.samples[0])
        md = format_report_markdown(report)
        self.assertIn("# Forensic Audit Summary: PA-FDCPA-001", md)
        self.assertIn("## Decimal Financial Summary (USD)", md)
        self.assertIn("## Salted HMAC-SHA256 PII Tokens", md)
        self.assertNotIn(self.samples[0].patient_name, md)


if __name__ == "__main__":
    unittest.main()
