#!/usr/bin/env python3
"""Fixture-backed tests for legal_language and disclosure_control.

Runs each linter as a subprocess against temporary fixture trees and asserts
exit codes (0 pass, 1 violation, 2 usage error) plus JSONL finding shape --
never brittle full-stdout snapshots.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
LEGAL = SCRIPTS_DIR / "legal_language.py"
DISCLOSURE = SCRIPTS_DIR / "disclosure_control.py"


def run_linter(script: Path, target: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [sys.executable, str(script), str(target), *extra],
        capture_output=True, text=True, env=env, check=False,
    )


def jsonl_findings(stdout: str) -> list[dict]:
    return [json.loads(line) for line in stdout.splitlines() if line.strip()]


class LinterFixtureTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="safety_lint_")
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # --- legal_language -------------------------------------------------

    def test_legal_clean_tree_passes(self) -> None:
        (self.root / "doc.md").write_text("The plan may cover this service.\n", encoding="utf-8")
        proc = run_linter(LEGAL, self.root)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_legal_true_positive_flags(self) -> None:
        (self.root / "bad.md").write_text("We guarantee approval and we are your attorney.\n", encoding="utf-8")
        proc = run_linter(LEGAL, self.root)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("legal-absolute-guarantee", proc.stdout)
        self.assertIn("legal-claim-attorney", proc.stdout)

    def test_legal_allowlist_suppresses_one_rule_only(self) -> None:
        (self.root / "bad.md").write_text("We guarantee approval.\n", encoding="utf-8")
        (self.root / ".legal_language_allowlist").write_text(
            "bad.md\tlegal-absolute-guarantee\n", encoding="utf-8"
        )
        proc = run_linter(LEGAL, self.root)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_legal_jsonl_shape(self) -> None:
        (self.root / "bad.md").write_text("We guarantee approval.\n", encoding="utf-8")
        proc = run_linter(LEGAL, self.root, "--jsonl")
        self.assertEqual(proc.returncode, 1)
        findings = jsonl_findings(proc.stdout)
        self.assertEqual(len(findings), 1)
        finding = findings[0]
        for field in ("tool", "rule", "severity", "file", "line", "span", "message"):
            self.assertIn(field, finding)
        self.assertEqual(finding["tool"], "legal_language")
        self.assertEqual(finding["rule"], "legal-absolute-guarantee")
        self.assertEqual(finding["file"], "bad.md")
        self.assertEqual(finding["line"], 1)
        self.assertEqual(finding["span"], "guarantee")

    def test_legal_unqualified_advice_and_outcome_rules(self) -> None:
        (self.root / "advice.md").write_text(
            "You must file now. This is guaranteed to win.\n", encoding="utf-8"
        )
        proc = run_linter(LEGAL, self.root)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("legal-unqualified-advice", proc.stdout)
        self.assertIn("legal-outcome-guarantee", proc.stdout)

    def test_legal_disclaimer_line_is_exempt(self) -> None:
        (self.root / "advice.md").write_text(
            "You must file now. Not legal advice.\n", encoding="utf-8"
        )
        self.assertEqual(run_linter(LEGAL, self.root).returncode, 0)

    def test_disclosure_identifier_requires_marker(self) -> None:
        (self.root / "export.txt").write_text("POLICY-99887766\n", encoding="utf-8")
        proc = run_linter(DISCLOSURE, self.root)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("disclosure-identifier", proc.stdout)

        (self.root / "export.txt").write_text(
            "POLICY-99887766 [DISCLOSURE:HASHED]\n", encoding="utf-8"
        )
        self.assertEqual(run_linter(DISCLOSURE, self.root).returncode, 0)

    def test_legal_missing_target_is_usage_error(self) -> None:
        proc = run_linter(LEGAL, self.root / "does_not_exist")
        self.assertEqual(proc.returncode, 2)

    def test_legal_skips_non_utf8_files(self) -> None:
        (self.root / "binary.bin").write_bytes(b"\xff\xfe\x00\x01")
        (self.root / "binary.txt").write_bytes(b"\xff\xfe guarantee")
        proc = run_linter(LEGAL, self.root)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    # --- disclosure_control ---------------------------------------------

    def test_disclosure_missing_disclaimer_flagged(self) -> None:
        (self.root / "appeal.md").write_text("# Appeal guide\nAn appeal can help.\n", encoding="utf-8")
        proc = run_linter(DISCLOSURE, self.root)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("disclosure-missing-disclaimer", proc.stdout)

    def test_disclosure_present_disclaimer_passes(self) -> None:
        (self.root / "appeal.md").write_text(
            "# Appeal guide\nAn appeal can help. Not legal advice.\n", encoding="utf-8"
        )
        proc = run_linter(DISCLOSURE, self.root)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_disclosure_statute_citation_needs_verify_note(self) -> None:
        (self.root / "cite.md").write_text(
            "Under 42 Pa.C.S. 5525 an appeal may apply. Not legal advice.\n", encoding="utf-8"
        )
        proc = run_linter(DISCLOSURE, self.root)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("disclosure-missing-statute-verify", proc.stdout)

        (self.root / "cite.md").write_text(
            "Under 42 Pa.C.S. 5525 an appeal may apply. Not legal advice. "
            "Verify the current text of the statute.\n",
            encoding="utf-8",
        )
        self.assertEqual(run_linter(DISCLOSURE, self.root).returncode, 0)

    def test_disclosure_ssn_flagged_and_allowlisted(self):
        (self.root / "fixture.json").write_text('{"ssn": "123-45-6789"}\n', encoding="utf-8")
        proc = run_linter(DISCLOSURE, self.root)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("disclosure-ssn", proc.stdout)

        (self.root / ".disclosure_control_allowlist").write_text(
            "fixture.json\tdisclosure-ssn\n", encoding="utf-8"
        )
        self.assertEqual(run_linter(DISCLOSURE, self.root).returncode, 0)

    def test_disclosure_jsonl_shape(self) -> None:
        (self.root / "fixture.json").write_text('{"ssn": "123-45-6789"}\n', encoding="utf-8")
        proc = run_linter(DISCLOSURE, self.root, "--jsonl")
        self.assertEqual(proc.returncode, 1)
        findings = jsonl_findings(proc.stdout)
        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding["tool"], "disclosure_control")
        self.assertEqual(finding["rule"], "disclosure-ssn")
        self.assertEqual(finding["severity"], "high")
        self.assertEqual(finding["span"], "123-45-6789")
        self.assertEqual(finding["line"], 1)

    def test_legal_negated_guarantee_not_flagged(self) -> None:
        (self.root / "neg.md").write_text(
            "Outcomes are not guaranteed to win, and there is no 100% chance of recovery.\n",
            encoding="utf-8",
        )
        proc = run_linter(LEGAL, self.root)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_disclosure_short_structured_ids_flagged(self) -> None:
        (self.root / "export.txt").write_text("MRN-12345 and ACCT_9981\n", encoding="utf-8")
        proc = run_linter(DISCLOSURE, self.root)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout.count("disclosure-identifier"), 2)

    def test_disclosure_prose_not_mistaken_for_identifier(self) -> None:
        (self.root / "prose.md").write_text(
            "The policy_id and policy_identifier fields feed the account_summary view.\n",
            encoding="utf-8",
        )
        proc = run_linter(DISCLOSURE, self.root)
        self.assertNotIn("disclosure-identifier", proc.stdout)

    def test_disclosure_preceding_line_marker_context(self) -> None:
        (self.root / "ctx.txt").write_text("[DISCLOSURE:HASHED]\nPOLICY-99887766\n", encoding="utf-8")
        proc = run_linter(DISCLOSURE, self.root)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_legal_disclaimer_only_exempts_its_own_line(self) -> None:
        (self.root / "block.md").write_text(
            "Not legal advice.\nWe guarantee approval.\n", encoding="utf-8"
        )
        proc = run_linter(LEGAL, self.root)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("block.md:2", proc.stdout)

    def test_disclosure_missing_target_is_usage_error(self) -> None:
        proc = run_linter(DISCLOSURE, self.root / "does_not_exist")
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
