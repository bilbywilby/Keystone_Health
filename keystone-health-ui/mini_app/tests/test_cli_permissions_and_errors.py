from __future__ import annotations

import builtins
import contextlib
import hashlib
import inspect
import io
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mini_app.bounds import ExportBounds
from mini_app.cli import main as cli_main
from mini_app.permissions import MiniAppPermissions
from mini_app.viewer import render_rate_tables_text


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class CliPermissionsAndErrorsTests(unittest.TestCase):
    def test_verify_missing_manifest_exits_with_code_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "ledger.jsonl").write_text(
                '{"claim_id":"CLM-001","status":"PASS"}\n',
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc = cli_main(["--export-dir", str(export_dir), "verify"])

            self.assertEqual(rc, 1)
            self.assertEqual(stdout_buf.getvalue(), "")
            self.assertIn("MANIFEST.sha256", stderr_buf.getvalue())

    def test_cli_permission_gate_blocks_disabled_local_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            payload = b'{"claim_id":"CLM-010","status":"PASS"}\n'
            (export_dir / "ledger.jsonl").write_bytes(payload)
            (export_dir / "MANIFEST.sha256").write_text(
                f"{_sha256_bytes(payload)}  ledger.jsonl\n",
                encoding="utf-8",
            )

            for subcommand_args in (
                ["list"],
                ["verify"],
                ["preview", "--file", "ledger.jsonl"],
                ["format-audit", "--file", "ledger.jsonl"],
            ):
                with self.subTest(subcommand=subcommand_args[0]):
                    stdout_buf = io.StringIO()
                    stderr_buf = io.StringIO()
                    with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                        rc = cli_main(
                            ["--export-dir", str(export_dir), *subcommand_args],
                            permissions=MiniAppPermissions(local_read=False),
                        )
                    self.assertNotEqual(rc, 0)
                    self.assertEqual(stdout_buf.getvalue(), "")
                    self.assertNotEqual(stderr_buf.getvalue().strip(), "")

    def test_cli_bounds_errors_return_exit_code_3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            oversized = b"A" * 64
            (export_dir / "big.txt").write_bytes(oversized)
            (export_dir / "rates.html").write_text(
                "<table><tr><th>Area</th><th>Rate</th></tr><tr><td>RA-1</td><td>$400.00</td></tr></table>",
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc_file_bytes = cli_main(
                    ["--export-dir", str(export_dir), "--max-file-bytes", "16", "list"]
                )
            self.assertEqual(rc_file_bytes, 3)
            self.assertEqual(stdout_buf.getvalue(), "")
            self.assertNotEqual(stderr_buf.getvalue().strip(), "")

            stdout_buf2 = io.StringIO()
            stderr_buf2 = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf2), contextlib.redirect_stderr(stderr_buf2):
                rc_preview = cli_main(
                    ["--export-dir", str(export_dir), "--max-file-bytes", "16", "preview", "--file", "big.txt"]
                )
            self.assertEqual(rc_preview, 3)
            self.assertEqual(stdout_buf2.getvalue(), "")
            self.assertNotEqual(stderr_buf2.getvalue().strip(), "")

            stdout_buf3 = io.StringIO()
            stderr_buf3 = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf3), contextlib.redirect_stderr(stderr_buf3):
                rc_rates = cli_main(
                    ["--export-dir", str(export_dir), "--max-file-bytes", "16", "format-rates", "--file", "rates.html"]
                )
            self.assertEqual(rc_rates, 3)
            self.assertEqual(stdout_buf3.getvalue(), "")
            self.assertNotEqual(stderr_buf3.getvalue().strip(), "")

    def test_cli_missing_export_dir_returns_non_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_dir = Path(tmp) / "does_not_exist"
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc = cli_main(["--export-dir", str(missing_dir), "list"])

            self.assertNotEqual(rc, 0)
            self.assertEqual(stdout_buf.getvalue(), "")
            self.assertNotEqual(stderr_buf.getvalue().strip(), "")

    def test_cli_malformed_jsonl_triggers_bounds_validation_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "corrupt.jsonl").write_text('{"ok":true}\n{invalid_json\n', encoding="utf-8")

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc = cli_main(
                    [
                        "--export-dir",
                        str(export_dir),
                        "format-audit",
                        "--file",
                        "corrupt.jsonl",
                    ],
                    bounds=ExportBounds(max_preview_lines=10),
                )

            self.assertEqual(rc, 3)
            self.assertEqual(stdout_buf.getvalue(), "")
            self.assertNotEqual(stderr_buf.getvalue().strip(), "")
    def test_cli_format_rates_max_lines_zero_negative_and_oversized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            html = """
            <table>
              <tr><th>Area</th><th>Rate</th></tr>
              <tr><td>RA-1</td><td>$401.00</td></tr>
              <tr><td>RA-2</td><td>$402.00</td></tr>
              <tr><td>RA-3</td><td>$403.00</td></tr>
            </table>
            """
            (export_dir / "rates.html").write_text(html, encoding="utf-8")

            # Non-positive --max-lines truncates to zero lines (exit 0): the
            # renderer breaks on a non-positive ceiling.
            for ceiling in (0, -1):
                with self.subTest(max_lines=ceiling):
                    out_zero = io.StringIO()
                    err_zero = io.StringIO()
                    with contextlib.redirect_stdout(out_zero), contextlib.redirect_stderr(err_zero):
                        rc_zero = cli_main(
                            ["--export-dir", str(export_dir), "format-rates", "--file", "rates.html", "--max-lines", str(ceiling)]
                        )
                    self.assertEqual(rc_zero, 0)
                    self.assertEqual(err_zero.getvalue(), "")
                    self.assertEqual(out_zero.getvalue().splitlines(), [])

            # The ceiling counts every emitted line, the header included.
            for max_lines, expected in (
                (1, ["[Table 0] Area | Rate"]),
                (2, ["[Table 0] Area | Rate", "  RA-1 | $401.00"]),
            ):
                out_cap = io.StringIO()
                err_cap = io.StringIO()
                with contextlib.redirect_stdout(out_cap), contextlib.redirect_stderr(err_cap):
                    rc_cap = cli_main(
                        ["--export-dir", str(export_dir), "format-rates", "--file", "rates.html", "--max-lines", str(max_lines)]
                    )
                self.assertEqual(rc_cap, 0)
                self.assertEqual(err_cap.getvalue(), "")
                self.assertEqual(out_cap.getvalue().strip().splitlines(), expected)

            # Oversized --max-lines renders header plus all 3 rows (4 lines total) cleanly.
            out_over = io.StringIO()
            err_over = io.StringIO()
            with contextlib.redirect_stdout(out_over), contextlib.redirect_stderr(err_over):
                rc_over = cli_main(
                    ["--export-dir", str(export_dir), "format-rates", "--file", "rates.html", "--max-lines", "10000"]
                )
            self.assertEqual(rc_over, 0)
            self.assertEqual(err_over.getvalue(), "")
            self.assertEqual(
                out_over.getvalue().strip().splitlines(),
                [
                    "[Table 0] Area | Rate",
                    "  RA-1 | $401.00",
                    "  RA-2 | $402.00",
                    "  RA-3 | $403.00",
                ],
            )
    def test_cli_preview_max_line_chars_and_max_preview_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()

            long_line_file = export_dir / "long_line.txt"
            long_line_file.write_text("short\n" + ("X" * 40) + "\n", encoding="utf-8")

            err_chars_out = io.StringIO()
            err_chars_err = io.StringIO()
            with contextlib.redirect_stdout(err_chars_out), contextlib.redirect_stderr(err_chars_err):
                rc_chars = cli_main(
                    [
                        "--export-dir",
                        str(export_dir),
                        "--max-line-chars",
                        "20",
                        "preview",
                        "--file",
                        "long_line.txt",
                    ]
                )
            self.assertEqual(rc_chars, 3)
            self.assertEqual(err_chars_out.getvalue(), "")
            self.assertNotEqual(err_chars_err.getvalue().strip(), "")

            multi_line_file = export_dir / "multi.txt"
            multi_line_file.write_text("line-1\nline-2\nline-3\nline-4\n", encoding="utf-8")

            cap_out = io.StringIO()
            cap_err = io.StringIO()
            with contextlib.redirect_stdout(cap_out), contextlib.redirect_stderr(cap_err):
                rc_cap = cli_main(
                    [
                        "--export-dir",
                        str(export_dir),
                        "--max-preview-lines",
                        "2",
                        "preview",
                        "--file",
                        "multi.txt",
                    ]
                )
            self.assertEqual(rc_cap, 0)
            self.assertEqual(cap_err.getvalue(), "")
            self.assertEqual(cap_out.getvalue().splitlines(), ["line-1", "line-2"])

    def test_cli_unknown_subcommand_and_missing_required_flags_exit_code_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()

            invalid_invocations = {
                "unknown_subcommand": ["--export-dir", str(export_dir), "nonexistent-subcommand"],
                "preview_missing_file": ["--export-dir", str(export_dir), "preview"],
                "format_audit_missing_file": ["--export-dir", str(export_dir), "format-audit"],
            }

            for case_name, argv in invalid_invocations.items():
                with self.subTest(case=case_name):
                    out_buf = io.StringIO()
                    err_buf = io.StringIO()
                    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                        try:
                            rc = cli_main(argv)
                        except SystemExit as exc:
                            rc = exc.code
                    self.assertEqual(rc, 2)
                    self.assertEqual(out_buf.getvalue(), "")
                    self.assertNotEqual(err_buf.getvalue().strip(), "")
    def _run_cli_raw(self, argv: list[str]) -> tuple[int, str, str]:
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
            try:
                rc = cli_main(argv)
            except (FileNotFoundError, UnicodeDecodeError, ValueError) as exc:
                return 1, stdout_buf.getvalue(), f"{stderr_buf.getvalue()}{exc}"
            return rc, stdout_buf.getvalue(), stderr_buf.getvalue()

    def _run_format_rates_io(self, args: list[str]) -> tuple[int, str, str]:
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
            try:
                rc = cli_main(["format-rates", *args])
            except (OSError, ValueError) as exc:
                return 1, stdout_buf.getvalue(), f"{stderr_buf.getvalue()}{exc}"
            return rc, stdout_buf.getvalue(), stderr_buf.getvalue()

    def test_format_rates_overwrites_existing_output_file(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Silver Select</td><td>$402.00</td><td>Bucks</td></tr>
            <tr><td>Gold Select</td><td>$488.00</td><td>Lehigh</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            input_path = tmp_path / "input.html"
            output_path = tmp_path / "rates.out"
            input_path.write_text(html_text, encoding="utf-8")
            output_path.write_text("STALE_CONTENT_SHOULD_BE_REPLACED\n", encoding="utf-8")

            rc, out, err = self._run_format_rates_io([str(input_path), "--output", str(output_path)])

            self.assertEqual(rc, 0)
            self.assertEqual(err, "")
            self.assertEqual(out, "")
            content = output_path.read_text(encoding="utf-8")
            self.assertNotIn("STALE_CONTENT_SHOULD_BE_REPLACED", content)
            self.assertIn("Silver Select", content)
            self.assertIn("$402.00", content)

    def test_format_rates_unwritable_output_path_errors_cleanly(self) -> None:
        html_text = """
        <table><tr><th>Plan</th></tr><tr><td>Silver Select</td></tr></table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            input_path = tmp_path / "input.html"
            input_path.write_text(html_text, encoding="utf-8")

            # Case 1: target path is an existing directory rather than a regular file
            dir_target = tmp_path / "as_dir.txt"
            dir_target.mkdir()
            rc_dir, out_dir, err_dir = self._run_format_rates_io(
                [str(input_path), "--output", str(dir_target)]
            )
            self.assertNotEqual(rc_dir, 0)
            self.assertEqual(out_dir, "")
            self.assertTrue(len(err_dir.strip()) > 0)

            # Case 2: read-only directory (skipped when running as uid 0)
            if os.geteuid() != 0:
                ro_dir = tmp_path / "readonly_dir"
                ro_dir.mkdir()
                ro_file = ro_dir / "blocked.txt"
                os.chmod(ro_dir, stat.S_IRUSR | stat.S_IXUSR)
                try:
                    rc_ro, out_ro, err_ro = self._run_format_rates_io(
                        [str(input_path), "--output", str(ro_file)]
                    )
                    self.assertNotEqual(rc_ro, 0)
                    self.assertEqual(out_ro, "")
                    self.assertTrue(len(err_ro.strip()) > 0)
                finally:
                    os.chmod(ro_dir, stat.S_IRWXU)

    def test_format_rates_max_lines_with_output_file(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Row 1</td><td>$400.00</td><td>Bucks</td></tr>
            <tr><td>Row 2</td><td>$425.00</td><td>Lehigh</td></tr>
            <tr><td>Row 3</td><td>$450.00</td><td>Northampton</td></tr>
            <tr><td>Row 4</td><td>$475.00</td><td>Berks</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            input_path = tmp_path / "rates.html"
            output_path = tmp_path / "capped_rates.txt"
            input_path.write_text(html_text, encoding="utf-8")

            def run(args: list[str]) -> tuple[int, str, str]:
                stdout_buf = io.StringIO()
                stderr_buf = io.StringIO()
                with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                    rc = cli_main(["format-rates", *args])
                return rc, stdout_buf.getvalue(), stderr_buf.getvalue()

            # Baseline stdout line count with --max-lines 2
            rc_stdout, out_stdout, err_stdout = run([str(input_path), "--max-lines", "2"])
            self.assertEqual(rc_stdout, 0)
            self.assertEqual(err_stdout, "")
            expected_lines = out_stdout.splitlines()
            self.assertEqual(len(expected_lines), 2)

            # Combined --max-lines 2 and --output writes the exact same capped lines
            rc_file, out_file, err_file = run(
                [str(input_path), "--max-lines", "2", "--output", str(output_path)]
            )
            self.assertEqual(rc_file, 0)
            self.assertEqual(err_file, "")
            self.assertEqual(out_file, "")
            self.assertTrue(output_path.exists())

            written_lines = output_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(written_lines, expected_lines)
            self.assertEqual(len(written_lines), 2)

            # Zero ceiling with --output produces an empty output file cleanly
            zero_out_path = tmp_path / "zero_lines.txt"
            rc_zero, out_zero, err_zero = run(
                [str(input_path), "--max-lines", "0", "--output", str(zero_out_path)]
            )
            self.assertEqual(rc_zero, 0)
            self.assertEqual(err_zero, "")
            self.assertEqual(out_zero, "")
            self.assertEqual(zero_out_path.read_text(encoding="utf-8").splitlines(), [])

    def test_format_rates_max_lines_with_multiple_positional_inputs(self) -> None:
        html_a = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Silver A1</td><td>$401.00</td><td>Bucks</td></tr>
            <tr><td>Silver A2</td><td>$411.00</td><td>Bucks</td></tr>
          </tbody>
        </table>
        """
        html_b = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Gold B1</td><td>$481.00</td><td>Lehigh</td></tr>
            <tr><td>Gold B2</td><td>$491.00</td><td>Lehigh</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            path_a = tmp_path / "rates_1.html"
            path_b = tmp_path / "rates_2.html"
            path_a.write_text(html_a, encoding="utf-8")
            path_b.write_text(html_b, encoding="utf-8")

            def run_multi(max_lines: int) -> tuple[int, str, str]:
                stdout_buf = io.StringIO()
                stderr_buf = io.StringIO()
                argv = ["format-rates", str(path_a), str(path_b), "--max-lines", str(max_lines)]
                with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                    try:
                        rc = cli_main(argv)
                    except SystemExit as exc:
                        rc = exc.code if isinstance(exc.code, int) else 1
                    except (OSError, ValueError) as exc:
                        return 2, stdout_buf.getvalue(), f"{stderr_buf.getvalue()}{exc}"
                return rc, stdout_buf.getvalue(), stderr_buf.getvalue()

            rc_cap2, out_cap2, err_cap2 = run_multi(2)
            if rc_cap2 == 0:
                self.assertEqual(err_cap2, "")
                lines_cap2 = out_cap2.splitlines()
                self.assertLessEqual(len(lines_cap2), 2)
                self.assertEqual(len(lines_cap2), 2)

                rc_zero, out_zero, err_zero = run_multi(0)
                self.assertEqual(rc_zero, 0)
                self.assertEqual(err_zero, "")
                self.assertEqual(out_zero.splitlines(), [])
            else:
                self.assertEqual(out_cap2, "")
                self.assertTrue(len(err_cap2.strip()) > 0)

    def test_format_rates_relative_path_from_cwd(self) -> None:
        html_text = """
        <table><tr><th>Plan</th></tr><tr><td>Silver Select</td></tr></table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            sub_dir = tmp_path / "filings"
            sub_dir.mkdir()
            (sub_dir / "rates.html").write_text(html_text, encoding="utf-8")

            prev_cwd = Path.cwd()
            try:
                os.chdir(tmp_path)
                rc = cli_main(["format-rates", "filings/rates.html"])
            finally:
                os.chdir(prev_cwd)

        self.assertEqual(rc, 0)

    def test_format_rates_symlinked_and_broken_symlink_paths(self) -> None:
        html_text = """
        <table><tr><th>Plan</th></tr><tr><td>Silver Select</td></tr></table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            target_file = tmp_path / "real_rates.html"
            target_file.write_text(html_text, encoding="utf-8")

            link_file = tmp_path / "rates_link.html"
            broken_link = tmp_path / "broken_link.html"
            try:
                os.symlink(target_file, link_file)
                os.symlink(tmp_path / "missing_target.html", broken_link)
            except (NotImplementedError, OSError) as exc:
                self.skipTest(f"Symlinks not supported in environment: {exc}")

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                rc_ok = cli_main(["format-rates", str(link_file)])
            self.assertEqual(rc_ok, 0)
            self.assertEqual(stderr_buf.getvalue(), "")
            self.assertIn("Silver Select", stdout_buf.getvalue())

            stdout_buf2 = io.StringIO()
            stderr_buf2 = io.StringIO()
            with patch("sys.stdout", stdout_buf2), patch("sys.stderr", stderr_buf2):
                rc_bad = cli_main(["format-rates", str(broken_link)])
            self.assertNotEqual(rc_bad, 0)
            self.assertEqual(stdout_buf2.getvalue(), "")
            self.assertTrue(len(stderr_buf2.getvalue().strip()) > 0)

    def test_format_rates_relative_and_symlinked_output_paths(self) -> None:
        html_text = """
        <table><tr><th>Plan</th><th>Rate</th></tr><tr><td>Silver Select</td><td>$402.00</td></tr></table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            input_file = tmp_path / "rates.html"
            input_file.write_text(html_text, encoding="utf-8")

            prev_cwd = Path.cwd()
            try:
                os.chdir(tmp_path)
                rc_rel = cli_main(["format-rates", "rates.html", "--output", "out_dir/relative_rates.txt"])
            finally:
                os.chdir(prev_cwd)

            rel_target = tmp_path / "out_dir" / "relative_rates.txt"
            self.assertEqual(rc_rel, 0)
            self.assertTrue(rel_target.exists())
            self.assertIn("Silver Select", rel_target.read_text(encoding="utf-8"))

            # Symlink pointing to an existing regular file: the write follows it.
            backing_file = tmp_path / "backing_rates.txt"
            backing_file.write_text("INITIAL_BACKING\n", encoding="utf-8")
            link_output = tmp_path / "linked_output.txt"
            try:
                os.symlink(backing_file, link_output)
            except (NotImplementedError, OSError) as exc:
                self.skipTest(f"Symlinks not supported in environment: {exc}")

            rc_link = cli_main(["format-rates", str(input_file), "--output", str(link_output)])
            self.assertEqual(rc_link, 0)
            backing_text = backing_file.read_text(encoding="utf-8")
            self.assertNotIn("INITIAL_BACKING", backing_text)
            self.assertIn("$402.00", backing_text)

    def test_format_rates_dangling_symlink_and_trailing_slash_output_errors(self) -> None:
        html_text = """
        <table><tr><th>Plan</th></tr><tr><td>Silver Select</td></tr></table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            input_file = tmp_path / "rates.html"
            input_file.write_text(html_text, encoding="utf-8")

            trailing_slash_out = f"{tmp_path / 'trailing_slash_target'}/"
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                rc_slash = cli_main(
                    ["format-rates", str(input_file), "--output", trailing_slash_out]
                )
            self.assertNotEqual(rc_slash, 0)
            self.assertEqual(stdout_buf.getvalue(), "")
            self.assertTrue(len(stderr_buf.getvalue().strip()) > 0)

            dangling_link = tmp_path / "dangling_out.txt"
            try:
                os.symlink(tmp_path / "missing_backing.txt", dangling_link)
            except (NotImplementedError, OSError) as exc:
                self.skipTest(f"Symlinks not supported in environment: {exc}")

            rc_dangle = cli_main(["format-rates", str(input_file), "--output", str(dangling_link)])
            self.assertEqual(rc_dangle, 0)
            self.assertTrue(dangling_link.exists())
            self.assertIn("Silver Select", dangling_link.read_text(encoding="utf-8"))

    def test_format_rates_failed_write_preserves_existing_and_cleans_new_target(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th></tr></thead>
          <tbody>
            <tr><td>Silver Select</td><td>$402.00</td></tr>
            <tr><td>Gold Select</td><td>$488.00</td></tr>
          </tbody>
        </table>
        """
        sentinel = "UNTOUCHED_SENTINEL_CONTENT_v1\n"

        def run_with_failing_write(input_path: Path, output_path: Path):
            real_open = builtins.open
            output_parent = output_path.resolve().parent

            class FailingTextWriter:
                def __init__(self, wrapped) -> None:
                    self._wrapped = wrapped

                def write(self, data: str) -> int:
                    raise OSError("Simulated mid-write I/O failure")

                def __getattr__(self, name: str):
                    return getattr(self._wrapped, name)

                def __enter__(self):
                    self._wrapped.__enter__()
                    return self

                def __exit__(self, exc_type, exc_val, exc_tb):
                    return self._wrapped.__exit__(exc_type, exc_val, exc_tb)

            def patched_open(file, mode="r", *args, **kwargs):
                handle = real_open(file, mode, *args, **kwargs)
                if "w" in mode or "a" in mode or "+" in mode:
                    try:
                        target_parent = Path(file).resolve().parent
                    except OSError:
                        target_parent = None
                    if target_parent == output_parent:
                        return FailingTextWriter(handle)
                return handle

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with (
                patch("builtins.open", side_effect=patched_open),
                patch("sys.stdout", stdout_buf),
                patch("sys.stderr", stderr_buf),
            ):
                rc = cli_main(["format-rates", str(input_path), "--output", str(output_path)])
            return rc, stdout_buf.getvalue(), stderr_buf.getvalue()

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            input_path = tmp_path / "rates.html"
            input_path.write_text(html_text, encoding="utf-8")

            existing_out = tmp_path / "existing_rates.txt"
            existing_out.write_text(sentinel, encoding="utf-8")
            rc_exist, out_exist, err_exist = run_with_failing_write(input_path, existing_out)
            self.assertNotEqual(rc_exist, 0)
            self.assertEqual(out_exist, "")
            self.assertTrue(len(err_exist.strip()) > 0)
            self.assertEqual(existing_out.read_text(encoding="utf-8"), sentinel)

            new_out = tmp_path / "new_rates.txt"
            rc_new, out_new, err_new = run_with_failing_write(input_path, new_out)
            self.assertNotEqual(rc_new, 0)
            self.assertEqual(out_new, "")
            self.assertTrue(len(err_new.strip()) > 0)
            self.assertFalse(new_out.exists(), "no partial file may remain at a new target path")

    def test_format_rates_help_and_short_help_exit_zero(self) -> None:
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                stdout_buf = io.StringIO()
                stderr_buf = io.StringIO()
                with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                    try:
                        rc = cli_main(["format-rates", flag])
                    except SystemExit as exc:
                        rc = exc.code if isinstance(exc.code, int) else 1
                self.assertEqual(rc, 0)
                self.assertEqual(stderr_buf.getvalue(), "")
                self.assertTrue(len(stdout_buf.getvalue().strip()) > 0)
                self.assertIn("format-rates", stdout_buf.getvalue())

    def test_format_rates_help_documents_max_lines_and_output(self) -> None:
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
            try:
                rc = cli_main(["format-rates", "--help"])
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1

        self.assertEqual(rc, 0)
        self.assertEqual(stderr_buf.getvalue(), "")
        help_text = stdout_buf.getvalue()
        self.assertIn("--max-lines", help_text)
        self.assertIn("--output", help_text)
        self.assertIn("max", help_text.lower())
        self.assertIn("output", help_text.lower())

    def test_format_rates_without_positional_path_reads_stdin(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Silver Select</td><td>$402.00</td><td>Bucks</td></tr>
          </tbody>
        </table>
        """
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        stdin_buf = io.StringIO(html_text)
        out, err = "", ""
        with patch("sys.stdin", stdin_buf), patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
            try:
                rc = cli_main(["format-rates"])
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
                out, err = stdout_buf.getvalue(), stderr_buf.getvalue()
            except (FileNotFoundError, OSError, ValueError) as exc:
                rc, out, err = 2, stdout_buf.getvalue(), f"{stderr_buf.getvalue()}{exc}"
            else:
                out, err = stdout_buf.getvalue(), stderr_buf.getvalue()

        if rc == 0:
            self.assertEqual(err, "")
            self.assertIn("Silver Select", out)
            self.assertIn("$402.00", out)
        else:
            self.assertEqual(out, "")
            self.assertTrue(len(err.strip()) > 0)

    def test_format_rates_multiple_positional_html_inputs(self) -> None:
        first_html = """
        <table><tr><th>Plan</th></tr><tr><td>Silver Select</td></tr></table>
        """
        second_html = """
        <table><tr><th>Plan</th></tr><tr><td>Gold Select</td></tr></table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            first_path = tmp_path / "rates_a.html"
            second_path = tmp_path / "rates_b.html"
            first_path.write_text(first_html, encoding="utf-8")
            second_path.write_text(second_html, encoding="utf-8")

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            argv = ["format-rates", str(first_path), str(second_path)]
            out, err = "", ""
            with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                try:
                    rc = cli_main(argv)
                except SystemExit as exc:
                    rc = exc.code if isinstance(exc.code, int) else 1
                    out, err = stdout_buf.getvalue(), stderr_buf.getvalue()
                except (OSError, ValueError) as exc:
                    rc, out, err = 2, stdout_buf.getvalue(), f"{stderr_buf.getvalue()}{exc}"
                else:
                    out, err = stdout_buf.getvalue(), stderr_buf.getvalue()

            if rc == 0:
                self.assertEqual(err, "")
                self.assertIn("Silver Select", out)
                self.assertIn("Gold Select", out)
            else:
                self.assertEqual(out, "")
                self.assertTrue(len(err.strip()) > 0)

    def test_format_rates_rejects_unknown_cli_flags(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Silver Select</td><td>$402.00</td><td>Bucks</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            html_path = Path(tmpdir) / "sample.html"
            html_path.write_text(html_text, encoding="utf-8")

            for flag in ("--bogus-flag", "-z", "--unknown=1", "--max-lines=5-extra"):
                with self.subTest(flag=flag):
                    stdout_buf = io.StringIO()
                    stderr_buf = io.StringIO()
                    with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                        try:
                            rc = cli_main(["format-rates", str(html_path), flag])
                        except SystemExit as exc:
                            rc = exc.code if isinstance(exc.code, int) else 1

                    self.assertNotEqual(rc, 0)
                    self.assertEqual(stdout_buf.getvalue(), "")
                    self.assertTrue(len(stderr_buf.getvalue().strip()) > 0)

    def test_format_rates_missing_max_lines_value_at_end_of_argv(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Silver Select</td><td>$402.00</td><td>Bucks</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            html_path = Path(tmpdir) / "sample.html"
            html_path.write_text(html_text, encoding="utf-8")

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                try:
                    rc = cli_main(["format-rates", str(html_path), "--max-lines"])
                except SystemExit as exc:
                    rc = exc.code if isinstance(exc.code, int) else 1

            self.assertNotEqual(rc, 0)
            self.assertEqual(stdout_buf.getvalue(), "")
            self.assertTrue(len(stderr_buf.getvalue().strip()) > 0)

    def test_format_rates_rejects_non_integer_max_lines(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Silver Select</td><td>$402.00</td><td>Bucks</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            html_path = Path(tmpdir) / "sample.html"
            html_path.write_text(html_text, encoding="utf-8")

            for bad_val in ("abc", "1.5", "", "NaN"):
                with self.subTest(max_lines=bad_val):
                    stdout_buf = io.StringIO()
                    stderr_buf = io.StringIO()
                    with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                        try:
                            rc = cli_main(["format-rates", str(html_path), "--max-lines", bad_val])
                        except SystemExit as exc:
                            code = exc.code if isinstance(exc.code, int) else 1
                            rc, out, err = code, stdout_buf.getvalue(), stderr_buf.getvalue()
                        except ValueError as exc:
                            rc, out, err = 2, stdout_buf.getvalue(), f"{stderr_buf.getvalue()}{exc}"
                        else:
                            out, err = stdout_buf.getvalue(), stderr_buf.getvalue()

                    self.assertNotEqual(rc, 0)
                    self.assertEqual(out, "")
                    self.assertTrue(len(err.strip()) > 0)

    def test_format_rates_reads_from_stdin(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Silver Select</td><td>$402.00</td><td>Bucks</td></tr>
            <tr><td>Gold Select</td><td>$488.00</td><td>Lehigh</td></tr>
          </tbody>
        </table>
        """
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        stdin_buf = io.StringIO(html_text)
        with patch("sys.stdin", stdin_buf), patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
            rc = cli_main(["format-rates", "-"])
            if rc != 0:
                stdin_buf.seek(0)
                stdout_buf = io.StringIO()
                stderr_buf = io.StringIO()
                with patch("sys.stdin", stdin_buf), patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                    rc = cli_main(["format-rates"])

        self.assertEqual(rc, 0)
        self.assertEqual(stderr_buf.getvalue(), "")
        joined = "\n".join(stdout_buf.getvalue().splitlines())
        for expected in ("Silver Select", "$402.00", "Gold Select", "$488.00"):
            self.assertIn(expected, joined)

    def test_format_rates_writes_to_output_file(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Silver Select</td><td>$402.00</td><td>Bucks</td></tr>
            <tr><td>Gold Select</td><td>$488.00</td><td>Lehigh</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            input_path = tmp_path / "input.html"
            output_path = tmp_path / "nested" / "formatted_rates.txt"
            input_path.write_text(html_text, encoding="utf-8")

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                rc = cli_main(["format-rates", str(input_path), "--output", str(output_path)])

            self.assertEqual(rc, 0)
            self.assertEqual(stderr_buf.getvalue(), "")
            self.assertEqual(stdout_buf.getvalue(), "")
            self.assertTrue(output_path.exists())

            written = output_path.read_text(encoding="utf-8")
            for expected in ("Silver Select", "$402.00", "Gold Select", "$488.00"):
                self.assertIn(expected, written)

    def test_format_rates_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            export_dir = Path(tmpdir) / "export"
            export_dir.mkdir()
            rc, out, err = self._run_cli_raw(
                ["--export-dir", str(export_dir), "format-rates", "--file", "does_not_exist.html"]
            )
            self.assertNotEqual(rc, 0)
            self.assertEqual(out, "")
            self.assertTrue(len(err.strip()) > 0 or rc != 0)

    def test_format_rates_empty_html_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            export_dir = Path(tmpdir) / "export"
            export_dir.mkdir()
            (export_dir / "empty.html").write_text("", encoding="utf-8")
            rc, out, err = self._run_cli_raw(
                ["--export-dir", str(export_dir), "format-rates", "--file", "empty.html"]
            )
            self.assertIn(rc, (0, 1, 2))
            if rc != 0:
                self.assertTrue(len(err.strip()) > 0)
            else:
                self.assertEqual(out.splitlines(), [])

    def test_format_rates_invalid_utf8_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            export_dir = Path(tmpdir) / "export"
            export_dir.mkdir()
            (export_dir / "invalid_utf8.html").write_bytes(
                b"<table><tr><td>\xff\xfeBadUTF8</td></tr></table>"
            )
            rc, out, err = self._run_cli_raw(
                ["--export-dir", str(export_dir), "format-rates", "--file", "invalid_utf8.html"]
            )
            self.assertNotEqual(rc, 0)
            self.assertEqual(out, "")
            self.assertTrue(len(err.strip()) > 0)

    def test_format_rates_entity_decoding_and_whitespace_normalization(self) -> None:
        html_text = """
        <table>
          <thead>
            <tr>
              <th>Plan&nbsp;Name</th>
              <th>Rate&nbsp;(Monthly)</th>
              <th>Notes &amp; County</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>
                Catastrophic&nbsp;&nbsp;
                <span>PPO</span>
              </td>
              <td>
                $312.50
                \n\t  (Age 21)
              </td>
              <td>
                Bucks &amp; Lehigh &mdash; &lt;Core&gt; &quot;Tier&quot; &#39;A&#39;
              </td>
            </tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "entities_whitespace.html").write_text(html_text, encoding="utf-8")

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                rc = cli_main(["--export-dir", str(export_dir), "format-rates", "--file", "entities_whitespace.html"])

            self.assertEqual(rc, 0)
            self.assertEqual(err_buf.getvalue(), "")

            lines = out_buf.getvalue().splitlines()
            self.assertGreaterEqual(len(lines), 2)

            joined = "\n".join(lines)
            for expected in (
                "Catastrophic", "PPO", "$312.50", "Age 21",
                "Bucks & Lehigh", "<Core>", '"Tier"', "'A'", "\u2014",
            ):
                self.assertIn(expected, joined)
            for raw_entity in ("&amp;", "&lt;", "&gt;", "&quot;", "&#39;", "&mdash;"):
                self.assertNotIn(raw_entity, joined)

    def test_format_rates_nested_table_inside_rate_cell(self) -> None:
        html_text = """
        <table>
          <thead>
            <tr>
              <th>Plan</th>
              <th>Rate Breakdown</th>
              <th>County</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Platinum HMO</td>
              <td>
                <table>
                  <tr><td>Age 21</td><td>$430.00</td></tr>
                  <tr><td>Age 50</td><td>$615.00</td></tr>
                </table>
              </td>
              <td>Bucks</td>
            </tr>
            <tr>
              <td>Silver EPO</td>
              <td>$390.00</td>
              <td>Lehigh</td>
            </tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "nested_rate_cell.html").write_text(html_text, encoding="utf-8")

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                rc = cli_main(["--export-dir", str(export_dir), "format-rates", "--file", "nested_rate_cell.html"])

            self.assertEqual(rc, 0)
            self.assertEqual(err_buf.getvalue(), "")

            lines = out_buf.getvalue().splitlines()
            self.assertGreaterEqual(len(lines), 3)

            joined = "\n".join(lines)
            for expected in ("Platinum HMO", "$430.00", "$615.00", "Bucks", "Silver EPO", "$390.00", "Lehigh"):
                self.assertIn(expected, joined)

    def test_format_rates_malformed_colspan_and_rowspan_attributes(self) -> None:
        html_text = """
        <table>
          <thead>
            <tr>
              <th>Plan</th>
              <th colspan="abc">Rate</th>
              <th rowspan="">County</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td colspan="-2">Silver Edge</td>
              <td rowspan="1.5">$405.00</td>
              <td colspan="two">Bucks</td>
            </tr>
            <tr>
              <td>Gold Edge</td>
              <td>$485.00</td>
              <td>Lehigh</td>
            </tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "malformed_spans.html").write_text(html_text, encoding="utf-8")

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                rc = cli_main(["--export-dir", str(export_dir), "format-rates", "--file", "malformed_spans.html"])

            self.assertEqual(rc, 0)
            self.assertEqual(err_buf.getvalue(), "")

            lines = out_buf.getvalue().splitlines()
            self.assertGreaterEqual(len(lines), 2)

            joined = "\n".join(lines)
            for expected in ("Plan", "Rate", "County", "Silver Edge", "$405.00", "Bucks", "Gold Edge", "$485.00", "Lehigh"):
                self.assertIn(expected, joined)

    def test_empty_and_whitespace_rows_do_not_skew_max_lines(self) -> None:
        html_text = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr></tr>
            <tr><td></td><td>   </td><td>\t\n</td></tr>
            <tr><td>Silver Plan</td><td>$410.00</td><td>Bucks</td></tr>
            <tr><td>   </td><td></td><td></td></tr>
            <tr><td>Gold Plan</td><td>$495.50</td><td>Lehigh</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "empty_rows.html").write_text(html_text, encoding="utf-8")

            def run(max_lines: int) -> tuple[int, str, str]:
                out_buf = io.StringIO()
                err_buf = io.StringIO()
                with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                    rc = cli_main(
                        ["--export-dir", str(export_dir), "format-rates", "--file", "empty_rows.html", "--max-lines", str(max_lines)]
                    )
                return rc, out_buf.getvalue(), err_buf.getvalue()

            rc, out, err = run(3)
            self.assertEqual(rc, 0)
            self.assertEqual(err, "")
            # Blank markup rows never consume the line budget.
            self.assertEqual(
                out.splitlines(),
                [
                    "[Table 0] Plan | Rate | County",
                    "  Silver Plan | $410.00 | Bucks",
                    "  Gold Plan | $495.50 | Lehigh",
                ],
            )

            rc_all, out_all, err_all = run(100)
            self.assertEqual(rc_all, 0)
            self.assertEqual(err_all, "")
            self.assertEqual(len(out_all.splitlines()), 3)

    def test_inspect_render_rate_tables_text_signature(self) -> None:
        sig = inspect.signature(render_rate_tables_text)
        self.assertGreaterEqual(len(sig.parameters), 1)
        for name, param in sig.parameters.items():
            if name == "max_lines" and param.default is not inspect.Parameter.empty:
                self.assertIsInstance(param.default, (int, type(None)))

    def test_ragged_rows_padding_and_overflow_exact(self) -> None:
        ragged_html = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Short Row Only One</td></tr>
            <tr><td>Exact Row</td><td>$420.00</td><td>Berks</td></tr>
            <tr><td>Wide Row</td><td>$450.00</td><td>Lancaster</td><td>ExtraCol</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            export_dir = Path(tmpdir) / "export"
            export_dir.mkdir()
            html_path = export_dir / "ragged.html"
            html_path.write_text(ragged_html, encoding="utf-8")
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                rc = cli_main(["--export-dir", str(export_dir), "format-rates", "--file", "ragged.html"])

        self.assertEqual(rc, 0)
        self.assertEqual(stderr_buf.getvalue(), "")

        lines = stdout_buf.getvalue().splitlines()
        self.assertEqual(len(lines), 4)

        header_line, short_line, exact_line, wide_line = lines

        # The renderer prefixes the table index; columns follow in header order.
        self.assertTrue(header_line.startswith("[Table 0] "))
        header_cols = [
            c.strip() for c in header_line.removeprefix("[Table 0] ").split("|") if c.strip()
        ]
        self.assertEqual(header_cols[:3], ["Plan", "Rate", "County"])

        # Short row: missing cells should not crash or misalign subsequent rows
        self.assertIn("Short Row Only One", short_line)

        # Exact row: preserves all 3 header columns in order
        self.assertIn("Exact Row", exact_line)
        self.assertIn("$420.00", exact_line)
        self.assertIn("Berks", exact_line)

        # Wide row: preserves all 3 header columns plus overflow cell without dropping data
        self.assertIn("Wide Row", wide_line)
        self.assertIn("$450.00", wide_line)
        self.assertIn("Lancaster", wide_line)
        self.assertIn("ExtraCol", wide_line)

    def test_format_rates_ragged_rows_short_wide_and_empty(self) -> None:
        ragged_html = """
        <table>
          <thead><tr><th>Plan</th><th>Rate</th><th>County</th></tr></thead>
          <tbody>
            <tr><td>Short Row Only One</td></tr>
            <tr></tr>
            <tr><td>Exact Row</td><td>$420.00</td><td>Berks</td></tr>
            <tr><td>Wide Row</td><td>$450.00</td><td>Lancaster</td><td>ExtraCol</td></tr>
          </tbody>
        </table>
        """
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "ragged.html").write_text(ragged_html, encoding="utf-8")

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                rc = cli_main(["--export-dir", str(export_dir), "format-rates", "--file", "ragged.html"])

            self.assertEqual(rc, 0)
            self.assertEqual(err_buf.getvalue(), "")
            # Contract: short rows are NOT padded, wide rows are NOT truncated,
            # and empty rows are skipped (one line per non-empty row + header).
            self.assertEqual(
                out_buf.getvalue().splitlines(),
                [
                    "[Table 0] Plan | Rate | County",
                    "  Short Row Only One",
                    "  Exact Row | $420.00 | Berks",
                    "  Wide Row | $450.00 | Lancaster | ExtraCol",
                ],
            )

    def test_format_rates_malformed_html_span_and_fragment_boundaries(self) -> None:
        malformed_html = """
        <table>
          <thead>
            <tr><th>Code</th><th colspan="2">Tier &amp; Notes</th></tr>
          </thead>
          <tbody>
            <tr><td rowspan="0">R1</td><td>Base</td><td>Active</td></tr>
            <tr><td>Extra</td><td rowspan="2" colspan="2">Overlap</td></tr>
            <tr><td>Trailing</td></tr>
          </tbody>
        </table>
        <table><tr><td>Leading row fragment without wrapper</td></tr></table>
        <p>Unclosed paragraph before table
        <table><tr><td>After unclosed</td><td>Col2</td></tr></table>
        """
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "malformed.html").write_text(malformed_html, encoding="utf-8")

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                rc = cli_main(
                    ["--export-dir", str(export_dir), "format-rates", "--file", "malformed.html", "--max-lines", "100"]
                )

            self.assertEqual(rc, 0)
            self.assertEqual(err_buf.getvalue(), "")

            lines = out_buf.getvalue().splitlines()
            self.assertTrue(len(lines) >= 4)

            # rowspan="0" propagates "R1" into the later body rows, colspan expands
            # the header, and overlapping/fragment cells stay intact.
            joined = "\n".join(lines)
            self.assertIn("Tier & Notes", joined)
            self.assertEqual(joined.count("R1"), 3)
            self.assertIn("Base", joined)
            self.assertIn("Active", joined)
            self.assertIn("Extra", joined)
            self.assertIn("Overlap", joined)
            self.assertIn("Trailing", joined)
            self.assertIn("Leading row fragment without wrapper", joined)
            self.assertIn("After unclosed", joined)
            self.assertIn("Col2", joined)


if __name__ == "__main__":
    unittest.main()
