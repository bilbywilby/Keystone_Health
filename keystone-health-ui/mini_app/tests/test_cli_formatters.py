from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from mini_app.cli import main as cli_main


class CliFormatterSubcommandTests(unittest.TestCase):
    def test_format_audit_subcommand_outputs_records_and_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "audit.jsonl").write_text(
                '{"claim_id":"CLM-201","status":"FLAG"}\n'
                '{"claim_id":"CLM-202","status":"PASS"}\n',
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc = cli_main([
                    "--export-dir",
                    str(export_dir),
                    "--max-preview-lines",
                    "1",
                    "format-audit",
                    "--file",
                    "audit.jsonl",
                ])

            self.assertEqual(rc, 0)
            self.assertEqual(stderr_buf.getvalue(), "")
            out_lines = stdout_buf.getvalue().strip().splitlines()
            self.assertEqual(len(out_lines), 1)
            self.assertIn("claim_id=CLM-201", out_lines[0])
            self.assertIn("status=FLAG", out_lines[0])

    def test_format_audit_malformed_jsonl_exits_three_with_bounds_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "bad.jsonl").write_text("not-json-line\n", encoding="utf-8")

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc = cli_main([
                    "--export-dir",
                    str(export_dir),
                    "format-audit",
                    "--file",
                    "bad.jsonl",
                ])

            self.assertEqual(rc, 3)
            self.assertIn("BOUNDS_ERROR:", stderr_buf.getvalue())

    def test_format_rates_subcommand_renders_tables_and_respects_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "rates.html").write_text(
                "<table>"
                "<tr><th>Area</th><th>Rate</th></tr>"
                "<tr><td>RA-1</td><td>$400.00</td></tr>"
                "<tr><td>RA-2</td><td>$425.00</td></tr>"
                "</table>",
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc = cli_main([
                    "--export-dir",
                    str(export_dir),
                    "format-rates",
                    "--file",
                    "rates.html",
                    "--max-lines",
                    "2",
                ])

            self.assertEqual(rc, 0)
            self.assertEqual(stderr_buf.getvalue(), "")
            out_lines = stdout_buf.getvalue().strip().splitlines()
            self.assertEqual(out_lines, ["[Table 0] Area | Rate", "  RA-1 | $400.00"])

    def test_format_rates_oversized_file_exits_three(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "big_rates.html").write_text(
                "<table><tr><th>Area</th></tr><tr><td>RA-1-LONG-VALUE</td></tr></table>",
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc = cli_main([
                    "--export-dir",
                    str(export_dir),
                    "--max-file-bytes",
                    "16",
                    "format-rates",
                    "--file",
                    "big_rates.html",
                ])

            self.assertEqual(rc, 3)
            self.assertIn("BOUNDS_ERROR:", stderr_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
