"""Unit tests for the publication-safety language linter."""

import contextlib
import io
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
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = ll.main(list(argv))
        return code, buf.getvalue()

    def test_exit_codes_exclude_and_strict(self):
        with tempfile.TemporaryDirectory() as d:
            docs = Path(d) / "docs"
            docs.mkdir()
            (docs / "bad.md").write_text("This was fraud.\n")
            (docs / "skip.md").write_text("This was fraud.\n")
            (docs / "warn.md").write_text("Possible unbundling is flagged for review.\n")
            (docs / "ignored.py").write_text("fraud = 1\n")

            code, out = self.run_main(str(docs))
            self.assertEqual(code, 1)
            self.assertNotIn("ignored.py", out)

            code, _ = self.run_main(str(docs), "--exclude", "bad.md", "--exclude", "skip.md")
            self.assertEqual(code, 0)
            code, _ = self.run_main(str(docs), "--exclude", "bad.md",
                                    "--exclude", "skip.md", "--strict")
            self.assertEqual(code, 1)

    def test_allow_flag(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.txt"
            f.write_text("criminal history record\n")
            self.assertEqual(self.run_main(str(f))[0], 1)
            self.assertEqual(self.run_main(str(f), "--allow", "criminal")[0], 0)


if __name__ == "__main__":
    unittest.main()
