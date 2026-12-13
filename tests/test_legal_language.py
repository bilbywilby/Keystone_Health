"""Unit tests for the publication-safety language linter."""

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import legal_language as ll  # noqa: E402


def rules(findings, severity=None):
    return {f.rule for f in findings if severity is None or f.severity == severity}


class TestBannedTerms(unittest.TestCase):
    def test_accusations_are_errors(self):
        f = ll.lint("The provider committed fraud and overcharged the patient.")
        self.assertEqual(rules(f, ll.ERROR),
                         {"ACCUSATION-FRAUD", "ACCUSATION-OVERCHARGE"})

    def test_identifier_form_is_caught(self):
        self.assertIn("ACCUSATION-OVERCHARGE", rules(ll.lint("Status: CRITICAL_OVERCHARGE")))

    def test_word_boundaries(self):
        self.assertEqual(ll.lint("A stealthy, robust, fraternal group."), [])
        self.assertIn("ACCUSATION-FRAUD", rules(ll.lint("They were defrauded.")))

    def test_deception_and_legal_conclusions(self):
        self.assertIn("ACCUSATION-DECEPTION", rules(ll.lint("It was a scam.")))
        self.assertEqual(rules(ll.lint("This is illegal and a kickback.")),
                         {"LEGAL-CONCLUSION"})

    def test_imputed_intent(self):
        self.assertIn("IMPUTED-INTENT", rules(ll.lint("They knowingly billed twice.")))

    def test_position_is_reported(self):
        f = ll.lint("ok\nThey committed fraud.")
        self.assertEqual((f[0].line, f[0].col), (2, 16))


class TestCodeSpansAndBlocks(unittest.TestCase):
    def test_inline_code_spans_skipped_and_columns_preserved(self):
        f = ll.lint("Use `CRITICAL_OVERCHARGE` then they committed fraud.")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0].line, f[0].col, f[0].rule), (1, 47, "ACCUSATION-FRAUD"))

    def test_multi_backtick_inline_span_and_unqualified_pct_ignored(self):
        f = ll.lint("Code `` `240% billed` `` and real text: 240% billed.")
        self.assertEqual([(item.line, item.col, item.rule) for item in f],
                         [(1, 1, "NEEDS-QUALIFIER")])

    def test_backtick_fences_are_skipped_and_line_numbers_preserved(self):
        doc = "\n".join([
            "Intro paragraph.",
            "```python",
            "CRITICAL_OVERCHARGE = True",
            "msg = 'fraud <!-- legal-ok -->'",
            "rates_pct = '240%'",
            "```",
            "After fence: They committed fraud.",
        ])
        f = ll.lint(doc)
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0].line, f[0].rule), (7, "ACCUSATION-FRAUD"))

    def test_tilde_fences_and_longer_fence_closing(self):
        doc = "\n".join([
            "~~~~",
            "~~~",
            "still inside tilde block: illegal kickback",
            "~~~~",
            "Outside tilde block: 240% billed.",
        ])
        f = ll.lint(doc)
        self.assertEqual([(item.line, item.rule) for item in f],
                         [(5, "NEEDS-QUALIFIER")])

    def test_multi_backtick_span_masks_inner_single_backticks(self):
        self.assertEqual(ll._strip_inline_code("`` a ` b ``"), " " * 11)

    def test_legal_ok_inside_inline_code_does_not_suppress(self):
        f = ll.lint("`legal-ok:` fraud")
        self.assertIn("ACCUSATION-FRAUD", rules(f))

    def test_rewrite_neutral_leaves_code_spans_and_fences_intact(self):
        text = "fraud outside `fraud inside`\n```\nfraud fenced\n```\n"
        rewritten = ll.rewrite_neutral(text)
        self.assertNotIn("fraud outside", rewritten)
        self.assertIn("fraud inside", rewritten)
        self.assertIn("fraud fenced", rewritten)
        self.assertEqual(ll.rewrite_neutral(rewritten), rewritten)

    def test_unclosed_backtick_is_left_literal(self):
        self.assertEqual(ll._strip_inline_code("a ` b"), "a ` b")

    def test_adjacent_runs_are_masked_independently(self):
        self.assertEqual(ll._strip_inline_code("``a`` `b`"), " " * 9)

    def test_triple_run_does_not_match_a_double_span(self):
        self.assertEqual(ll._strip_inline_code("```a``` ``b``"), " " * 13)

    def test_has_neutral_framing_helper(self):
        self.assertTrue(ll.has_neutral_framing("flagged for review"))
        self.assertFalse(ll.has_neutral_framing("provider billed"))


class TestNeutralAndWarnings(unittest.TestCase):
    def test_neutral_language_is_clean(self):
        self.assertEqual(ll.lint(
            "Claim 123 shows a 238% variance from the benchmark and is flagged for review."), [])

    def test_billing_allegation_is_warning_only(self):
        f = ll.lint("Possible unbundling is flagged for review.")
        self.assertEqual(rules(f, ll.ERROR), set())
        self.assertIn("BILLING-ALLEGATION", rules(f, ll.WARN))

    def test_certainty_and_soft_conclusion_warn(self):
        f = ll.lint("This clearly shows a violation.")
        self.assertEqual(rules(f, ll.WARN), {"ABSOLUTE-CERTAINTY", "LEGAL-CONCLUSION-SOFT"})

    def test_unqualified_figure_warns(self):
        self.assertIn("NEEDS-QUALIFIER", rules(ll.lint("The provider charged 240% more.")))


class TestSuppressionAndAllow(unittest.TestCase):
    def test_inline_suppression_with_reason(self):
        self.assertEqual(ll.lint(
            "Fraud Statute <!-- legal-ok: quoting statute title -->"), [])

    def test_inline_suppression_without_reason_is_an_error(self):
        f = ll.lint("Fraud <!-- legal-ok -->")
        self.assertIn("INLINE-SUPPRESSION-NEEDS-REASON", rules(f))
        self.assertIn("ACCUSATION-FRAUD", rules(f))

    def test_allow_list(self):
        self.assertEqual(ll.lint("criminal history record", allow={"criminal"}), [])


class TestPublicLabels(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(ll.public_label("CRITICAL_OVERCHARGE"),
                         "High variance - priority review")

    def test_every_label_passes_the_linter(self):
        for label in ll.PUBLIC_LABELS.values():
            self.assertEqual(ll.lint(label), [], label)

    def test_unknown_status_fails_closed(self):
        with self.assertRaises(ValueError):
            ll.public_label("SOMETHING_NEW")


class TestCli(unittest.TestCase):
    def run_main(self, *argv):
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            code = ll.main(list(argv))
        return code, stdout_buf.getvalue(), stderr_buf.getvalue()

    def test_exit_codes_exclude_and_strict(self):
        with tempfile.TemporaryDirectory() as d:
            docs = Path(d) / "docs"
            docs.mkdir()
            (docs / "bad.md").write_text("This was fraud.\n")
            (docs / "skip.md").write_text("This was fraud.\n")
            (docs / "warn.md").write_text("Possible unbundling is flagged for review.\n")
            (docs / "ignored.py").write_text("fraud = 1\n")

            code, out, _ = self.run_main(str(docs))
            self.assertEqual(code, 1)
            self.assertNotIn("ignored.py", out)

            code, _, _ = self.run_main(str(docs), "--exclude", "bad.md", "--exclude", "skip.md")
            self.assertEqual(code, 0)
            code, _, _ = self.run_main(str(docs), "--exclude", "bad.md",
                                       "--exclude", "skip.md", "--strict")
            self.assertEqual(code, 1)

    def test_allow_flag(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.txt"
            f.write_text("criminal history record\n")
            self.assertEqual(self.run_main(str(f))[0], 1)
            self.assertEqual(self.run_main(str(f), "--allow", "criminal")[0], 0)

    def test_format_json_output_and_counts(self):
        with tempfile.TemporaryDirectory() as d:
            docs = Path(d) / "docs"
            docs.mkdir()
            err_file = docs / "err.md"
            warn_file = docs / "warn.md"
            err_file.write_text("This was fraud.\n")
            warn_file.write_text("Possible unbundling is flagged for review.\n")

            code, out, _ = self.run_main(str(docs), "--format", "json")
            self.assertEqual(code, 1)
            self.assertEqual(ll.validate_json_report_str(out), [])
            payload = json.loads(out)
            self.assertEqual(payload["files"], [str(err_file), str(warn_file)])
            self.assertEqual(payload["summary"], {"files": 2, "errors": 1, "warnings": 1})
            self.assertEqual(len(payload["findings"]), 2)
            first = payload["findings"][0]
            self.assertEqual(first["path"], str(err_file))
            self.assertEqual(first["rule"], "ACCUSATION-FRAUD")
            self.assertEqual(first["severity"], "error")
            self.assertEqual((first["line"], first["col"]), (1, 10))

    def test_validate_json_cli_flag_valid_and_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            doc = Path(d) / "sample.md"
            doc.write_text("This was fraud.\n")
            _, json_out, _ = self.run_main(str(doc), "--format", "json")

            valid_report = Path(d) / "valid.json"
            valid_report.write_text(json_out)

            code, out, err = self.run_main("--validate-json", str(valid_report))
            self.assertEqual(code, 0)
            self.assertIn("valid JSON report", out)
            self.assertEqual(err, "")

            invalid_report = Path(d) / "invalid.json"
            bad_obj = json.loads(json_out)
            bad_obj["summary"]["errors"] = 99
            invalid_report.write_text(json.dumps(bad_obj))

            code, _, err = self.run_main("--validate-json", str(invalid_report))
            self.assertEqual(code, 1)
            self.assertIn("summary.errors", err)


class TestJsonSchemaValidation(unittest.TestCase):
    def _sample_report(self):
        return {
            "files": ["docs/a.md", "docs/b.md"],
            "findings": [
                {
                    "path": "docs/a.md",
                    "line": 1,
                    "col": 10,
                    "rule": "ACCUSATION-FRAUD",
                    "severity": "error",
                    "match": "fraud",
                    "message": "Alleges fraud, which is a legal conclusion we cannot make.",
                    "suggestion": "Describe the observed variance and say it is flagged for review.",
                },
                {
                    "path": "docs/b.md",
                    "line": 3,
                    "col": 10,
                    "rule": "BILLING-ALLEGATION",
                    "severity": "warn",
                    "match": "unbundling",
                    "message": "Characterises a billing practice rather than describing a data point.",
                    "suggestion": "Say 'possible code-bundling question' or describe the variance.",
                },
            ],
            "summary": {"files": 2, "errors": 1, "warnings": 1},
        }

    def test_valid_report_passes(self):
        self.assertEqual(ll.validate_json_report(self._sample_report()), [])

    def test_invalid_json_string_fails(self):
        errs = ll.validate_json_report_str("{not valid json")
        self.assertEqual(len(errs), 1)
        self.assertTrue(errs[0].startswith("invalid JSON:"))

    def test_non_dict_root_and_missing_keys(self):
        self.assertTrue(ll.validate_json_report(["not", "a", "dict"]))
        incomplete = {"files": []}
        errs = ll.validate_json_report(incomplete)
        self.assertTrue(any("missing required top-level keys" in e for e in errs))

    def test_unexpected_top_and_finding_keys(self):
        bad = self._sample_report()
        bad["extra_top"] = 123
        bad["findings"][0]["extra_finding"] = "nope"
        errs = ll.validate_json_report(bad)
        self.assertTrue(any("unexpected top-level keys" in e for e in errs))
        self.assertTrue(any("unexpected keys" in e for e in errs))

    def test_invalid_line_col_severity_and_rule(self):
        bad = self._sample_report()
        bad["findings"][0]["line"] = 0
        bad["findings"][0]["col"] = -2
        bad["findings"][0]["severity"] = "critical"
        bad["findings"][0]["rule"] = "MADE-UP-RULE"
        bad["summary"]["errors"] = 99
        errs = ll.validate_json_report(bad)
        self.assertGreaterEqual(len(errs), 5)

    def test_summary_count_mismatches_caught(self):
        bad_files_count = copy.deepcopy(self._sample_report())
        bad_files_count["summary"]["files"] = 99
        self.assertTrue(any("summary.files" in e for e in ll.validate_json_report(bad_files_count)))

        bad_warn_count = copy.deepcopy(self._sample_report())
        bad_warn_count["summary"]["warnings"] = 0
        self.assertTrue(any("summary.warnings" in e for e in ll.validate_json_report(bad_warn_count)))


class TestSarifOutput(unittest.TestCase):
    def run_main(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = ll.main(list(argv))
        return code, buf.getvalue()

    def test_format_sarif_structure_and_locations(self):
        with tempfile.TemporaryDirectory() as d:
            docs = Path(d) / "docs"
            docs.mkdir()
            err_file = docs / "err.md"
            warn_file = docs / "warn.md"
            err_file.write_text("This was fraud.\n")
            warn_file.write_text("Possible unbundling is flagged for review.\n")

            code, out = self.run_main(str(docs), "--format", "sarif")
            self.assertEqual(code, 1)
            self.assertEqual(ll.validate_sarif_report_str(out), [])
            sarif = json.loads(out)

            self.assertEqual(sarif["version"], "2.1.0")
            self.assertIn("$schema", sarif)
            self.assertEqual(len(sarif["runs"]), 1)

            run = sarif["runs"][0]
            driver = run["tool"]["driver"]
            self.assertEqual(driver["name"], "legal_language")
            rule_ids = {r["id"] for r in driver["rules"]}
            self.assertTrue({"ACCUSATION-FRAUD", "BILLING-ALLEGATION", "NEEDS-QUALIFIER"}.issubset(rule_ids))

            results = run["results"]
            self.assertEqual(len(results), 2)

            r0 = results[0]
            self.assertEqual(r0["ruleId"], "ACCUSATION-FRAUD")
            self.assertEqual(r0["level"], "error")
            loc0 = r0["locations"][0]["physicalLocation"]
            self.assertEqual(loc0["artifactLocation"]["uri"], str(err_file))
            self.assertEqual((loc0["region"]["startLine"], loc0["region"]["startColumn"]), (1, 10))

            r1 = results[1]
            self.assertEqual(r1["ruleId"], "BILLING-ALLEGATION")
            self.assertEqual(r1["level"], "warning")
            loc1 = r1["locations"][0]["physicalLocation"]
            self.assertEqual(loc1["artifactLocation"]["uri"], str(warn_file))
            self.assertEqual((loc1["region"]["startLine"], loc1["region"]["startColumn"]), (1, 10))

    def test_format_sarif_clean_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            clean_file = Path(d) / "clean.md"
            clean_file.write_text("Claim 123 shows a 238% variance from the benchmark and is flagged for review.\n")

            code, out = self.run_main(str(clean_file), "--format", "sarif")
            self.assertEqual(code, 0)
            self.assertEqual(ll.validate_sarif_report_str(out), [])
            sarif = json.loads(out)
            self.assertEqual(sarif["runs"][0]["results"], [])


class TestSarifSchemaValidation(unittest.TestCase):
    def _valid_sarif(self):
        return {
            "$schema": ll.SARIF_SCHEMA_URL,
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "legal_language",
                            "rules": [
                                {
                                    "id": "ACCUSATION-FRAUD",
                                    "shortDescription": {"text": "Alleges fraud."},
                                }
                            ],
                        }
                    },
                    "results": [
                        {
                            "ruleId": "ACCUSATION-FRAUD",
                            "level": "error",
                            "message": {"text": "Matched 'fraud'."},
                            "locations": [
                                {
                                    "physicalLocation": {
                                        "artifactLocation": {"uri": "docs/a.md"},
                                        "region": {"startLine": 1, "startColumn": 10},
                                    }
                                }
                            ],
                        }
                    ],
                }
            ],
        }

    def test_valid_sarif_passes(self):
        self.assertEqual(ll.validate_sarif_report(self._valid_sarif()), [])

    def test_invalid_sarif_json_string_fails(self):
        errs = ll.validate_sarif_report_str("not-json")
        self.assertEqual(len(errs), 1)
        self.assertTrue(errs[0].startswith("invalid JSON:"))

    def test_version_and_runs_validation(self):
        bad = copy.deepcopy(self._valid_sarif())
        bad["version"] = "1.0.0"
        bad["runs"] = []
        errs = ll.validate_sarif_report(bad)
        self.assertTrue(any("SARIF version" in e for e in errs))
        self.assertTrue(any("runs" in e for e in errs))

    def test_undeclared_rule_invalid_level_and_bad_region(self):
        bad = copy.deepcopy(self._valid_sarif())
        res = bad["runs"][0]["results"][0]
        res["ruleId"] = "UNDECLARED-RULE"
        res["level"] = "fatal"
        res["locations"][0]["physicalLocation"]["region"]["startLine"] = 0
        res["locations"][0]["physicalLocation"]["region"]["startColumn"] = -1
        errs = ll.validate_sarif_report(bad)
        self.assertTrue(any("not declared in driver.rules" in e for e in errs))
        self.assertTrue(any("level invalid" in e for e in errs))
        self.assertTrue(any("startLine" in e for e in errs))
        self.assertTrue(any("startColumn" in e for e in errs))


if __name__ == "__main__":
    unittest.main()

# --- SARIF & --validate-json Edge-Case Tests ---
import os
import shutil
import subprocess
import tempfile


class TestSarifAndValidateJsonEdgeCases(unittest.TestCase):
    def setUp(self) -> None:
        scratch_root = os.environ.get("TMPDIR") or None
        self.scratch = Path(tempfile.mkdtemp(prefix="ll_edge_", dir=scratch_root))

    def tearDown(self) -> None:
        shutil.rmtree(self.scratch, ignore_errors=True)

    def _minimal_sarif(self) -> dict:
        return {
            "version": "2.1.0",
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "legal_language",
                            "rules": [
                                {
                                    "id": "LL001",
                                    "shortDescription": {"text": "Sample rule"},
                                    "help": {"text": "Use neutral phrasing."},
                                    "defaultConfiguration": {"level": "warning"},
                                }
                            ],
                        }
                    },
                    "results": [
                        {
                            "ruleId": "LL001",
                            "level": "warning",
                            "message": {"text": "Sample finding"},
                            "locations": [
                                {
                                    "physicalLocation": {
                                        "artifactLocation": {"uri": "sample.md"},
                                        "region": {"startLine": 1, "startColumn": 1},
                                    }
                                }
                            ],
                        }
                    ],
                }
            ],
        }

    def test_malformed_sarif_top_level_and_missing_runs(self) -> None:
        # Validators return a list of error strings; they do not raise.
        for bad_payload in [
            "not-valid-json{{{",
            json.dumps(["array", "not", "object"]),
            json.dumps({"version": "2.1.0"}),
            json.dumps({"version": "2.1.0", "runs": "not-a-list"}),
            json.dumps({"version": "2.1.0", "runs": []}),
        ]:
            with self.subTest(payload=bad_payload):
                self.assertNotEqual(ll.validate_sarif_report_str(bad_payload), [])

    def test_malformed_sarif_result_location_structure(self) -> None:
        sarif = self._minimal_sarif()
        self.assertEqual(ll.validate_sarif_report(sarif), [])
        sarif["runs"][0]["results"][0]["locations"] = [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": "sample.md"},
                    "region": {"startLine": 0},
                }
            }
        ]
        errs = ll.validate_sarif_report(sarif)
        self.assertTrue(any("startLine" in e for e in errs), errs)

    def test_missing_rule_descriptor_for_result_rule_id(self) -> None:
        sarif = self._minimal_sarif()
        sarif["runs"][0]["results"][0]["ruleId"] = "LL999_UNREGISTERED"
        errs = ll.validate_sarif_report(sarif)
        self.assertTrue(any("not declared" in e for e in errs), errs)

    def test_missing_rule_descriptor_fields_in_driver_rules(self) -> None:
        sarif = self._minimal_sarif()
        sarif["runs"][0]["tool"]["driver"]["rules"] = [{"id": "LL001"}]
        self.assertNotEqual(ll.validate_sarif_report(sarif), [])

    def test_cli_validate_json_missing_argument_and_nonexistent_file(self) -> None:
        cli_path = Path(__file__).resolve().parent.parent / "src" / "legal_language.py"
        missing_arg = subprocess.run(
            [sys.executable, str(cli_path), "--validate-json"],
            capture_output=True,
            text=True,
            cwd=str(self.scratch),
        )
        self.assertNotEqual(missing_arg.returncode, 0)

        bogus_file = self.scratch / "does_not_exist.json"
        missing_file = subprocess.run(
            [sys.executable, str(cli_path), "--validate-json", str(bogus_file)],
            capture_output=True,
            text=True,
            cwd=str(self.scratch),
        )
        self.assertNotEqual(missing_file.returncode, 0)
        self.assertTrue((missing_file.stderr or missing_file.stdout).strip())

    def test_cli_validate_json_corrupt_json_file(self) -> None:
        cli_path = Path(__file__).resolve().parent.parent / "src" / "legal_language.py"
        corrupt = self.scratch / "corrupt_report.json"
        corrupt.write_text("{broken json", encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(cli_path), "--validate-json", str(corrupt)],
            capture_output=True,
            text=True,
            cwd=str(self.scratch),
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue((proc.stderr or proc.stdout).strip())
