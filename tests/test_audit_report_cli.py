"""Tests for the human-readable forensic audit report CLI."""

from __future__ import annotations

import csv
import io
import json
import os
import stat
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from src.audit_report_cli import (
    EXIT_OVERWRITE_BLOCKED,
    evaluate_notice_readiness,
    filter_report_findings,
    group_claims_by_entity,
    main,
    render_group_summaries,
    render_json,
    render_jsonl,
    render_report,
    render_triage_csv,
    render_triage_summary,
    resolve_input_paths,
)
from src.or_engine import NoticeTemplateCode, OrEngine
from src.schema import ClaimRecord, PiiSanitizer

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "claims"
KEY = b"k" * 32
SALT = b"s" * 16
AS_OF = date(2026, 12, 11)


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class ReportRenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sanitizer = PiiSanitizer(KEY, SALT)
        self.engine = OrEngine()

    def _render(self, name: str, **kwargs: object) -> str:
        claim = ClaimRecord.from_dict(_load(name), self.sanitizer)
        report = self.engine.audit_claim(claim, as_of_date=AS_OF)
        return render_report(claim, report, **kwargs)

    def test_markdown_contains_flagged_finding_and_recommended_notice(self) -> None:
        text = self._render("expired_contract_claim.json")

        for expected in (
            "# Keystone Health - Forensic Audit Summary",
            "Claim CLM-SOL-0001",
            "PSEUDO_",
            "PA-SOL-5525",
            "42 Pa.C.S. § 5525(a)",
            "CRITICAL",
            "TEMPLATE_B",
            "2026-12-25",
            "Draft notice",
            "Informational audit summary only; not legal advice.",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, text)

    def test_no_raw_pii_in_any_rendered_report(self) -> None:
        names = (
            "expired_contract_claim.json",
            "nsa_oon_emergency.json",
            "501r_eca_statement.json",
        )
        raw_values: set[str] = set()
        for name in names:
            for value in (_load(name).get("patient") or {}).values():
                if isinstance(value, str) and len(value) >= 6:
                    raw_values.add(value)
            raw_values.add(str(_load(name).get("source_claim_number")))

        for name in names:
            for markdown in (True, False):
                text = self._render(name, markdown=markdown, include_notice=True)
                for value in raw_values:
                    with self.subTest(name=name, markdown=markdown, value=value[:12]):
                        self.assertNotIn(value, text)

    def test_text_format_has_no_markdown_markers(self) -> None:
        text = self._render("expired_contract_claim.json", markdown=False)

        self.assertIn("Claim CLM-SOL-0001", text)
        self.assertIn("42 Pa.C.S. § 5525(a)", text)
        self.assertIn("[CRITICAL] PA-SOL-5525", text)
        self.assertNotIn("# Keystone", text)
        self.assertNotIn("```text", text)
        self.assertNotIn("| Severity |", text)

    def test_draft_notice_can_be_omitted(self) -> None:
        with_notice = self._render("expired_contract_claim.json", include_notice=True)
        without_notice = self._render("expired_contract_claim.json", include_notice=False)

        self.assertIn("Draft notice", with_notice)
        self.assertNotIn("Draft notice", without_notice)
        self.assertIn("Draft notice", self._render("expired_contract_claim.json"))


class CliTests(unittest.TestCase):
    def test_cli_emits_report_without_pii(self) -> None:
        stdout = io.StringIO()
        with patch.dict(
            os.environ,
            {
                "KEYSTONE_PII_HMAC_KEY": KEY.decode(),
                "KEYSTONE_PII_HMAC_SALT": SALT.decode(),
            },
            clear=False,
        ), redirect_stdout(stdout):
            status = main(
                [
                    "--input",
                    str(FIXTURES / "expired_contract_claim.json"),
                    "--as-of",
                    AS_OF.isoformat(),
                ]
            )

        text = stdout.getvalue()
        self.assertEqual(status, 0)
        self.assertIn("Claim CLM-SOL-0001", text)
        self.assertIn("TEMPLATE_B", text)
        self.assertNotIn("Synthetic Patient Alpha", text)
        self.assertNotIn("000-00-0001", text)

    def test_cli_writes_atomic_output_with_mode_0600(self) -> None:
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "report.md"
        with patch.dict(
            os.environ,
            {
                "KEYSTONE_PII_HMAC_KEY": KEY.decode(),
                "KEYSTONE_PII_HMAC_SALT": SALT.decode(),
            },
            clear=False,
        ):
            status = main(
                [
                    "--input",
                    str(FIXTURES / "nsa_oon_emergency.json"),
                    "--as-of",
                    AS_OF.isoformat(),
                    "--output",
                    str(target),
                ]
            )

        self.assertEqual(status, 0)
        self.assertIn("NSA-149-410", target.read_text(encoding="utf-8"))
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_missing_key_fails_closed_without_leaking_input(self) -> None:
        stderr = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stderr(stderr):
            status = main(["--input", str(FIXTURES / "expired_contract_claim.json")])

        self.assertEqual(status, 2)
        self.assertIn("requires a PII sanitizer", stderr.getvalue())
        self.assertNotIn("Synthetic Patient Alpha", stderr.getvalue())

    def test_tokenized_input_needs_no_key(self) -> None:
        sanitizer = PiiSanitizer(KEY, SALT)
        claim = ClaimRecord.from_dict(_load("501r_eca_statement.json"), sanitizer)
        tokenized = Path(self.enterContext(tempfile.TemporaryDirectory())) / "tokenized.json"
        tokenized.write_text(claim.to_json(), encoding="utf-8")

        stdout = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stdout(stdout):
            status = main(["--input", str(tokenized), "--no-notice"])

        self.assertEqual(status, 0)
        self.assertIn("Claim CLM-501R-0003", stdout.getvalue())
        self.assertNotIn("Draft notice", stdout.getvalue())


class TriageAndInteractionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sanitizer = PiiSanitizer(KEY, SALT)
        self.engine = OrEngine()
        self.names = (
            "expired_contract_claim.json",
            "nsa_oon_emergency.json",
            "501r_eca_statement.json",
        )
        self.items = []
        for name in self.names:
            claim = ClaimRecord.from_dict(_load(name), self.sanitizer)
            self.items.append((claim, self.engine.audit_claim(claim, as_of_date=AS_OF)))

    def _env(self) -> dict[str, str]:
        return {
            "KEYSTONE_PII_HMAC_KEY": KEY.decode(),
            "KEYSTONE_PII_HMAC_SALT": SALT.decode(),
        }

    def test_guidance_is_human_readable_and_toggleable(self) -> None:
        claim, report = self.items[0]
        with_guidance = render_report(claim, report)
        without_guidance = render_report(claim, report, include_guidance=False)

        self.assertIn("Plain-language guidance", with_guidance)
        self.assertIn("What this means", with_guidance)
        self.assertIn("What to do next", with_guidance)
        self.assertIn("Avoid a partial payment", with_guidance)
        self.assertNotIn("Plain-language guidance", without_guidance)

    def test_triage_summary_counts_and_orders_by_deadline(self) -> None:
        summary = render_triage_summary(self.items, as_of=AS_OF)

        self.assertIn("Triage Summary", summary)
        self.assertIn("**Claims reviewed:** 3", summary)
        self.assertIn("CRITICAL: 3", summary)
        self.assertIn("HIGH: 1", summary)
        self.assertIn("**Time-barred claims:** 1", summary)
        self.assertIn("[CLM-SOL-0001](#claim-clm-sol-0001)", summary)
        self.assertLess(summary.index("CLM-SOL-0001"), summary.index("CLM-NSA-0002"))
        self.assertLess(summary.index("CLM-NSA-0002"), summary.index("CLM-501R-0003"))
        self.assertIn("14d left", summary)

        late = render_triage_summary(self.items, as_of=date(2027, 5, 1))
        self.assertIn("overdue", late)

    def test_triage_summary_has_no_raw_pii(self) -> None:
        summary = render_triage_summary(self.items, as_of=AS_OF)
        for name in self.names:
            for value in (_load(name).get("patient") or {}).values():
                if isinstance(value, str) and len(value) >= 6:
                    with self.subTest(value=value[:12]):
                        self.assertNotIn(value, summary)

    def test_summary_only_omits_claim_detail(self) -> None:
        stdout = io.StringIO()
        with patch.dict(os.environ, self._env(), clear=False), redirect_stdout(stdout):
            status = main(
                ["--input", *[str(FIXTURES / n) for n in self.names],
                 "--as-of", AS_OF.isoformat(), "--summary-only"]
            )

        text = stdout.getvalue()
        self.assertEqual(status, 0)
        self.assertIn("Triage Summary", text)
        self.assertNotIn("## Claim CLM-SOL-0001", text)
        self.assertNotIn("Plain-language guidance", text)
        self.assertNotIn("Draft notice", text)

    def test_no_summary_flag_omits_dashboard(self) -> None:
        stdout = io.StringIO()
        with patch.dict(os.environ, self._env(), clear=False), redirect_stdout(stdout):
            status = main(
                ["--input", str(FIXTURES / self.names[0]), "--as-of", AS_OF.isoformat(),
                 "--no-summary"]
            )

        text = stdout.getvalue()
        self.assertEqual(status, 0)
        self.assertNotIn("Triage Summary", text)
        self.assertIn("## Claim CLM-SOL-0001", text)

    def test_fail_on_critical_exit_code(self) -> None:
        argv = ["--input", str(FIXTURES / self.names[0]), "--as-of", AS_OF.isoformat()]
        with patch.dict(os.environ, self._env(), clear=False), redirect_stdout(io.StringIO()):
            self.assertEqual(main(argv), 0)
            self.assertEqual(main([*argv, "--fail-on-critical"]), 3)

    def test_output_feedback_and_date_warning(self) -> None:
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "report.md"
        stderr = io.StringIO()
        with patch.dict(os.environ, self._env(), clear=False), redirect_stderr(stderr):
            status = main(
                ["--input", str(FIXTURES / self.names[1]), "--as-of", "2020-01-01",
                 "--output", str(target), "--no-notice"]
            )

        self.assertEqual(status, 0)
        self.assertIn("Wrote claim report(s) for 1 claim(s)", stderr.getvalue())
        self.assertIn("1 critical finding(s)", stderr.getvalue())
        self.assertIn("as-of date precedes 1 service date(s)", stderr.getvalue())

    def test_missing_key_error_is_actionable(self) -> None:
        stderr = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stderr(stderr):
            status = main(["--input", str(FIXTURES / self.names[0])])

        self.assertEqual(status, 2)
        self.assertIn("KEYSTONE_PII_HMAC_KEY", stderr.getvalue())
        self.assertIn("KEYSTONE_PII_HMAC_SALT", stderr.getvalue())
        self.assertIn("tokenized", stderr.getvalue())

    def test_detail_sections_follow_triage_priority(self) -> None:
        stdout = io.StringIO()
        with patch.dict(os.environ, self._env(), clear=False), redirect_stdout(stdout):
            status = main(
                ["--input", *[str(FIXTURES / n) for n in self.names],
                 "--as-of", AS_OF.isoformat()]
            )

        self.assertEqual(status, 0)
        text = stdout.getvalue()
        positions = [
            text.index(f"## Claim {claim_id}")
            for claim_id in ("CLM-SOL-0001", "CLM-NSA-0002", "CLM-501R-0003")
        ]
        self.assertEqual(positions, sorted(positions))

    def test_help_documents_flags_and_exit_codes(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout), self.assertRaises(SystemExit) as caught:
            main(["--help"])

        self.assertEqual(caught.exception.code, 0)
        for token in (
            "--fail-on-critical",
            "--summary-only",
            "--check-only",
            "--group-by",
            "--force",
            "exit codes",
            "0  success (all enabled gates passed)",
        ):
            self.assertIn(token, stdout.getvalue())


class JsonAndFilterCliTests(unittest.TestCase):
    names = (
        "expired_contract_claim.json",
        "nsa_oon_emergency.json",
        "501r_eca_statement.json",
    )

    def setUp(self) -> None:
        self.sanitizer = PiiSanitizer(KEY, SALT)
        self.engine = OrEngine()
        self.as_of = AS_OF.isoformat()
        self.env = {
            "KEYSTONE_PII_HMAC_KEY": KEY.decode(),
            "KEYSTONE_PII_HMAC_SALT": SALT.decode(),
        }

    def _run(self, *extra: str) -> str:
        stdout = io.StringIO()
        with patch.dict(os.environ, self.env, clear=False), redirect_stdout(stdout):
            status = main(
                [
                    "--input",
                    *[str(FIXTURES / n) for n in self.names],
                    "--as-of",
                    self.as_of,
                    *extra,
                ]
            )
        self.assertIn(status, (0, 3))
        return stdout.getvalue()

    def test_json_output_structure_counts_and_no_pii(self) -> None:
        text = self._run("--format", "json")
        parsed = json.loads(text)

        self.assertEqual(parsed["as_of"], self.as_of)
        self.assertEqual(parsed["claims_reviewed"], 3)
        self.assertEqual(parsed["severity_counts"]["CRITICAL"], 3)
        self.assertEqual(parsed["severity_counts"]["HIGH"], 1)
        self.assertEqual(parsed["time_barred_claims"], 1)
        self.assertEqual(len(parsed["claims"]), 3)
        for name in self.names:
            for value in (_load(name).get("patient") or {}).values():
                if isinstance(value, str) and len(value) >= 6:
                    with self.subTest(value=value[:12]):
                        self.assertNotIn(value, text)

    def test_jsonl_emits_one_object_per_claim(self) -> None:
        text = self._run("--format", "jsonl", "--no-guidance")
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]

        self.assertEqual(len(rows), 3)
        self.assertTrue(
            all("guidance" not in finding for row in rows for finding in row["findings"])
        )
        self.assertTrue(all(row["recommended_notice"] for row in rows))

    def test_rule_and_min_severity_filters(self) -> None:
        parsed = json.loads(
            self._run(
                "--format", "json", "--rule", "pa-sol-5525",
                "--min-severity", "CRITICAL",
            )
        )

        self.assertEqual(parsed["claims_reviewed"], 1)
        self.assertEqual(parsed["claims"][0]["claim_id"], "CLM-SOL-0001")
        self.assertEqual(
            [item["rule_id"] for item in parsed["claims"][0]["findings"]],
            ["PA-SOL-5525"],
        )

    def test_min_severity_high_keeps_high_and_above(self) -> None:
        parsed = json.loads(self._run("--format", "json", "--min-severity", "HIGH"))

        self.assertEqual(parsed["claims_reviewed"], 3)
        self.assertEqual(
            sum(parsed["severity_counts"].values()), 4
        )
        self.assertEqual(parsed["severity_counts"]["INFO"], 0)

    def test_filtered_out_critical_avoids_exit_code_three(self) -> None:
        stdout = io.StringIO()
        with patch.dict(os.environ, self.env, clear=False), redirect_stdout(stdout):
            status = main(
                [
                    "--input", *[str(FIXTURES / n) for n in self.names],
                    "--as-of", self.as_of, "--format", "jsonl",
                    "--rule", "NONEXISTENT-RULE", "--fail-on-critical",
                ]
            )

        self.assertEqual(status, 0)
        self.assertEqual(stdout.getvalue(), "")

    def test_filter_report_findings_is_case_insensitive(self) -> None:
        claim = ClaimRecord.from_dict(_load(self.names[0]), self.sanitizer)
        report = self.engine.audit_claim(claim, as_of_date=AS_OF)
        findings = filter_report_findings(report, rules=["  PA-SOL-5525  "])

        self.assertEqual([item.rule_id for item in findings], ["PA-SOL-5525"])


class NoticeAndCsvTests(unittest.TestCase):
    def setUp(self) -> None:
        sanitizer = PiiSanitizer(KEY, SALT)
        engine = OrEngine()
        self.items = []
        for name in JsonAndFilterCliTests.names:
            claim = ClaimRecord.from_dict(_load(name), sanitizer)
            self.items.append((claim, engine.audit_claim(claim, as_of_date=AS_OF)))

    def test_draft_notices_are_template_specific(self) -> None:
        phrases = (
            "time-barred under 42 Pa.C.S.",
            "No Surprises Act",
            "financial assistance screening",
        )
        for (claim, report), phrase in zip(self.items, phrases):
            with self.subTest(claim_id=claim.claim_id):
                self.assertIn(phrase, render_report(claim, report))

    def test_csv_export_is_deterministic_pii_free_and_ordered(self) -> None:
        text = render_triage_csv(self.items, as_of=AS_OF)
        rows = list(csv.DictReader(io.StringIO(text)))

        self.assertEqual(text, render_triage_csv(list(reversed(self.items)), as_of=AS_OF))
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            [row["claim_id"] for row in rows],
            ["CLM-SOL-0001", "CLM-NSA-0002", "CLM-501R-0003"],
        )
        self.assertEqual(rows[0]["lead_rule"], "PA-SOL-5525")
        self.assertEqual(rows[0]["days_remaining"], "14")
        self.assertEqual(rows[0]["time_barred"], "yes")
        for name in JsonAndFilterCliTests.names:
            for value in (_load(name).get("patient") or {}).values():
                if isinstance(value, str) and len(value) >= 6:
                    self.assertNotIn(value, text)

    def test_cli_csv_export_writes_0600_with_feedback(self) -> None:
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "triage.csv"
        stderr = io.StringIO()
        env = {
            "KEYSTONE_PII_HMAC_KEY": KEY.decode(),
            "KEYSTONE_PII_HMAC_SALT": SALT.decode(),
        }
        with patch.dict(os.environ, env, clear=False), redirect_stderr(stderr), redirect_stdout(io.StringIO()):
            status = main(
                [
                    "--input",
                    *[str(FIXTURES / n) for n in JsonAndFilterCliTests.names],
                    "--as-of", AS_OF.isoformat(),
                    "--export-csv", str(target),
                    "--summary-only",
                ]
            )

        self.assertEqual(status, 0)
        self.assertIn("Wrote triage CSV for 3 claim(s)", stderr.getvalue())
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)


def _load_fixture_pair(name: str) -> tuple[ClaimRecord, object]:
    claim = ClaimRecord.from_dict(_load(name), PiiSanitizer(KEY, SALT))
    return claim, OrEngine().audit_claim(claim, as_of_date=AS_OF)


class NoticeReadinessTests(unittest.TestCase):
    names = (
        "expired_contract_claim.json",
        "nsa_oon_emergency.json",
        "501r_eca_statement.json",
    )

    def test_all_fixture_notices_are_ready(self) -> None:
        for name in self.names:
            with self.subTest(fixture=name):
                claim, report = _load_fixture_pair(name)
                result = evaluate_notice_readiness(claim, report, as_of=AS_OF)
                self.assertTrue(result.ready, msg=f"blockers={result.blockers}")
                self.assertEqual(result.blockers, ())

    def test_missing_amount_and_future_service_date_block_notice(self) -> None:
        claim, report = _load_fixture_pair("expired_contract_claim.json")
        broken = replace(
            claim,
            service_date=date(2027, 1, 15),
            billing=replace(
                claim.billing,
                total_charge=Decimal("0.00"),
                balance_billed=Decimal("0.00"),
            ),
        )
        result = evaluate_notice_readiness(broken, report, as_of=AS_OF)

        self.assertFalse(result.ready)
        self.assertTrue(any("future" in item for item in result.blockers))
        self.assertTrue(any("disputed dollar figure" in item for item in result.blockers))

    def test_template_specific_statutory_blockers(self) -> None:
        nsa_claim, nsa_report = _load_fixture_pair("nsa_oon_emergency.json")
        non_nsa = replace(
            nsa_claim,
            emergency=False,
            provider_network=nsa_claim.facility_network,
        )
        result = evaluate_notice_readiness(non_nsa, nsa_report, as_of=AS_OF)
        self.assertFalse(result.ready)
        self.assertTrue(any("45 C.F.R." in item for item in result.blockers))

        sol_claim, sol_report = _load_fixture_pair("expired_contract_claim.json")
        premature = replace(sol_report, sol=replace(sol_report.sol, expired=False))
        sol_result = evaluate_notice_readiness(sol_claim, premature, as_of=AS_OF)
        self.assertFalse(sol_result.ready)
        self.assertTrue(any("42 Pa.C.S." in item for item in sol_result.blockers))

    def test_json_readiness_and_strict_flag_exit_four(self) -> None:
        claim, _ = _load_fixture_pair("nsa_oon_emergency.json")
        blocked = replace(
            claim,
            billing=replace(
                claim.billing,
                total_charge=Decimal("0.00"),
                balance_billed=Decimal("0.00"),
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "blocked.json"
            bad_path.write_text(blocked.to_json(), encoding="utf-8")
            stdout = io.StringIO()
            with patch.dict(os.environ, {}, clear=True), redirect_stdout(stdout):
                code = main(
                    ["-i", str(bad_path), "--as-of", AS_OF.isoformat(),
                     "--format", "json", "--strict-notice-readiness"]
                )

        self.assertEqual(code, 4)
        readiness = json.loads(stdout.getvalue())["claims"][0]["recommended_notice"]["readiness"]
        self.assertFalse(readiness["ready"])
        self.assertGreaterEqual(len(readiness["blockers"]), 1)


class ClaimGroupingTests(unittest.TestCase):
    def test_groups_claims_and_flags_exact_duplicates(self) -> None:
        first, first_report = _load_fixture_pair("nsa_oon_emergency.json")
        second, second_report = _load_fixture_pair("nsa_oon_emergency.json")
        third, third_report = _load_fixture_pair("501r_eca_statement.json")

        items = [
            (replace(first, claim_id="CLM-1", facility_npi="1111111111"),
             first_report, list(first_report.findings)),
            (replace(second, claim_id="CLM-2", facility_npi="1111111111"),
             second_report, list(second_report.findings)),
            (replace(third, claim_id="CLM-3", facility_npi="2222222222"),
             third_report, list(third_report.findings)),
        ]
        groups = group_claims_by_entity(items, group_by="facility")
        by_key = {group.group_key: group for group in groups}

        self.assertEqual(by_key["1111111111"].claim_count, 2)
        self.assertTrue(by_key["1111111111"].multi_claim_cluster)
        self.assertEqual(by_key["1111111111"].duplicate_claim_ids, ("CLM-2",))
        self.assertEqual(by_key["2222222222"].claim_count, 1)
        self.assertFalse(by_key["2222222222"].multi_claim_cluster)

    def test_group_rendering_has_no_raw_pii(self) -> None:
        claim, report = _load_fixture_pair("expired_contract_claim.json")
        rendered = render_group_summaries(
            group_claims_by_entity([(claim, report, list(report.findings))],
                                   group_by="facility")
        )
        for value in (_load("expired_contract_claim.json")["patient"]).values():
            if isinstance(value, str) and len(value) >= 6:
                self.assertNotIn(value, rendered)


class DirectoryIntakeAndCheckOnlyTests(unittest.TestCase):
    def test_resolve_input_paths_recurses_and_skips_non_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nested = root / "batch_a" / "nested"
            nested.mkdir(parents=True)
            (root / "notes.txt").write_text("ignore", encoding="utf-8")
            (nested / ".hidden.json").write_text("{}", encoding="utf-8")
            (nested / "b.json").write_text("{}", encoding="utf-8")
            (root / "a.json").write_text("{}", encoding="utf-8")

            paths = resolve_input_paths([root])
            self.assertEqual([path.name for path in paths], ["a.json", "b.json"])

    def test_resolve_input_paths_rejects_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "real.json"
            target.write_text("{}", encoding="utf-8")
            link = root / "link.json"
            link.symlink_to(target)

            with self.assertRaises(ValueError):
                resolve_input_paths([link])

    def test_check_only_suppresses_output_and_enforces_critical_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            claim_dir = Path(tmp) / "claims"
            nested = claim_dir / "2026"
            nested.mkdir(parents=True)
            claim, _ = _load_fixture_pair("nsa_oon_emergency.json")
            (nested / "claim.json").write_text(claim.to_json(), encoding="utf-8")
            out_file = Path(tmp) / "should_not_exist.md"

            stdout = io.StringIO()
            stderr = io.StringIO()
            with patch.dict(os.environ, {}, clear=True), redirect_stdout(stdout), redirect_stderr(stderr):
                code = main(
                    ["-i", str(claim_dir), "-o", str(out_file),
                     "--as-of", AS_OF.isoformat(), "--check-only", "--fail-on-critical"]
                )

            self.assertEqual(code, 3)
            self.assertEqual(stdout.getvalue(), "")
            self.assertFalse(out_file.exists())
            self.assertIn("Check complete for 1 claim(s)", stderr.getvalue())


class OverwriteSignalingTests(unittest.TestCase):
    def test_existing_output_blocks_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            claim, _ = _load_fixture_pair("nsa_oon_emergency.json")
            claim_path = root / "claim.json"
            claim_path.write_text(claim.to_json(), encoding="utf-8")
            out_path = root / "report.md"
            original = "# Existing Report - Do Not Clobber\n"
            out_path.write_text(original, encoding="utf-8")

            stderr = io.StringIO()
            with patch.dict(os.environ, {}, clear=True), redirect_stderr(stderr), redirect_stdout(io.StringIO()):
                code = main(
                    ["-i", str(claim_path), "-o", str(out_path),
                     "--as-of", AS_OF.isoformat()]
                )

            self.assertEqual(code, EXIT_OVERWRITE_BLOCKED)
            self.assertEqual(out_path.read_text(encoding="utf-8"), original)
            self.assertIn("--force", stderr.getvalue())

    def test_existing_csv_overwrites_with_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            claim, _ = _load_fixture_pair("nsa_oon_emergency.json")
            claim_path = root / "claim.json"
            claim_path.write_text(claim.to_json(), encoding="utf-8")
            csv_path = root / "triage.csv"
            csv_path.write_text("stale,header\n", encoding="utf-8")

            with patch.dict(os.environ, {}, clear=True), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = main(
                    ["-i", str(claim_path), "--export-csv", str(csv_path),
                     "--force", "--as-of", AS_OF.isoformat(), "--summary-only"]
                )

            self.assertEqual(code, 0)
            updated = csv_path.read_text(encoding="utf-8")
            self.assertNotIn("stale,header", updated)
            self.assertIn("claim_id", updated)


if __name__ == "__main__":
    unittest.main()
