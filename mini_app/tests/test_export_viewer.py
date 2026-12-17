from __future__ import annotations

import contextlib
import hashlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from mini_app.bounds import BoundsValidationError, ExportBounds
from mini_app.cli import main as cli_main
from mini_app.permissions import MiniAppPermissions, PermissionDeniedError
from mini_app.viewer import (
    format_jsonl_audit_records,
    format_rate_filing_tables,
    list_artifacts,
    preview_artifact,
    render_rate_tables_text,
    verify_artifacts,
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class KeystoneExportViewerTests(unittest.TestCase):
    def test_list_and_verify_matching_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            payload = b'{"claim_id":"c-1","status":"audited"}\n'
            (export_dir / "ledger.jsonl").write_bytes(payload)

            manifest_lines = [f"{_sha256_bytes(payload)}  ledger.jsonl\n"]
            manifest_path = export_dir / "MANIFEST.sha256"
            manifest_path.write_text("".join(manifest_lines), encoding="utf-8")

            listed = list_artifacts(export_dir)
            self.assertEqual([(x.rel_path, x.size_bytes) for x in listed], [("ledger.jsonl", len(payload))])

            results = verify_artifacts(export_dir, manifest_path)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].status, "MATCH")
            self.assertEqual(cli_main(["--export-dir", str(export_dir), "verify"]), 0)

    def test_verify_detects_mismatch_missing_and_extra(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            good_bytes = b"good\n"
            tampered_bytes = b"tampered\n"
            extra_bytes = b"extra\n"

            (export_dir / "ok.txt").write_bytes(good_bytes)
            (export_dir / "bad.txt").write_bytes(tampered_bytes)
            (export_dir / "unlisted.txt").write_bytes(extra_bytes)

            manifest_path = export_dir / "MANIFEST.sha256"
            manifest_path.write_text(
                "\n".join([
                    f"{_sha256_bytes(good_bytes)}  ok.txt",
                    f"{_sha256_bytes(good_bytes)}  bad.txt",
                    f"{_sha256_bytes(good_bytes)}  missing.txt",
                ]) + "\n",
                encoding="utf-8",
            )

            status_by_path = {r.rel_path: r.status for r in verify_artifacts(export_dir, manifest_path)}
            self.assertEqual(
                status_by_path,
                {
                    "ok.txt": "MATCH",
                    "bad.txt": "MISMATCH",
                    "missing.txt": "MISSING",
                    "unlisted.txt": "EXTRA",
                },
            )
            self.assertEqual(cli_main(["--export-dir", str(export_dir), "verify"]), 2)

    def test_adversarial_path_traversal_and_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            big = b"x" * 64
            (export_dir / "big.bin").write_bytes(big)
            manifest_path = export_dir / "MANIFEST.sha256"
            manifest_path.write_text(f"{_sha256_bytes(big)}  big.bin\n", encoding="utf-8")

            with self.assertRaises(BoundsValidationError):
                verify_artifacts(export_dir, manifest_path, bounds=ExportBounds(max_file_bytes=32))

            manifest_path.write_text(f"{_sha256_bytes(big)}  ../escape.txt\n", encoding="utf-8")
            with self.assertRaises(BoundsValidationError):
                verify_artifacts(export_dir, manifest_path)

            manifest_path.write_text("not-a-valid-sha256  big.bin\n", encoding="utf-8")
            with self.assertRaises(BoundsValidationError):
                verify_artifacts(export_dir, manifest_path)

    def test_adversarial_invalid_utf8_and_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            outside_file = Path(tmp) / "outside.txt"
            outside_file.write_text("secret", encoding="utf-8")
            export_dir.mkdir()

            bad_utf8 = export_dir / "bad_utf8.txt"
            bad_utf8.write_bytes(b"\xff\xfe\xfd")
            with self.assertRaises(BoundsValidationError):
                preview_artifact(export_dir, "bad_utf8.txt")

            link_path = export_dir / "link.txt"
            try:
                os.symlink(outside_file, link_path)
            except OSError:
                self.skipTest("Symlinks not permitted in current environment")

            with self.assertRaises(BoundsValidationError):
                list_artifacts(export_dir)

    def test_permission_gate_blocks_disabled_local_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            with self.assertRaises(PermissionDeniedError):
                list_artifacts(export_dir, permissions=MiniAppPermissions(local_read=False))


    def test_max_line_chars_enforced_on_preview_and_jsonl_summaries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()

            long_line = "L" * 40
            (export_dir / "notes.txt").write_text(long_line + "\n", encoding="utf-8")

            long_note = "N" * 45
            (export_dir / "audit_long.jsonl").write_text(
                f'{{"claim_id":"CLM-900","note":"{long_note}"}}\n',
                encoding="utf-8",
            )

            strict_line_bounds = ExportBounds(max_line_chars=24)
            with self.assertRaises(BoundsValidationError):
                preview_artifact(export_dir, "notes.txt", bounds=strict_line_bounds)
            with self.assertRaises(BoundsValidationError):
                format_jsonl_audit_records(export_dir, "audit_long.jsonl", bounds=strict_line_bounds)
            self.assertEqual(
                cli_main([
                    "--export-dir",
                    str(export_dir),
                    "--max-line-chars",
                    "24",
                    "format-audit",
                    "--file",
                    "audit_long.jsonl",
                ]),
                3,
            )

            generous_line_bounds = ExportBounds(max_line_chars=256)
            self.assertEqual(preview_artifact(export_dir, "notes.txt", bounds=generous_line_bounds), [long_line])
            records = format_jsonl_audit_records(export_dir, "audit_long.jsonl", bounds=generous_line_bounds)
            self.assertEqual(len(records), 1)
            self.assertIn(long_note, records[0].summary)

    def test_max_artifacts_enforced_on_export_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            files = {
                "a.txt": b"alpha\n",
                "b.txt": b"beta\n",
                "c.txt": b"gamma\n",
            }
            for name, content in files.items():
                (export_dir / name).write_bytes(content)

            manifest_path = export_dir / "MANIFEST.sha256"
            manifest_path.write_text(
                "\n".join(f"{_sha256_bytes(content)}  {name}" for name, content in sorted(files.items())) + "\n",
                encoding="utf-8",
            )

            too_low = ExportBounds(max_artifacts=2)
            with self.assertRaises(BoundsValidationError):
                list_artifacts(export_dir, bounds=too_low)
            with self.assertRaises(BoundsValidationError):
                verify_artifacts(export_dir, manifest_path, bounds=too_low)
            self.assertEqual(
                cli_main(["--export-dir", str(export_dir), "--max-artifacts", "2", "list"]),
                3,
            )

            exact = ExportBounds(max_artifacts=3)
            listed = list_artifacts(export_dir, bounds=exact)
            self.assertEqual([x.rel_path for x in listed], ["a.txt", "b.txt", "c.txt"])
            verified = verify_artifacts(export_dir, manifest_path, bounds=exact)
            self.assertEqual([(r.rel_path, r.status) for r in verified], [
                ("a.txt", "MATCH"),
                ("b.txt", "MATCH"),
                ("c.txt", "MATCH"),
            ])

    def test_max_path_depth_enforced_on_nested_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            nested_dir = export_dir / "a" / "b" / "c" / "d"
            nested_dir.mkdir(parents=True)
            nested_file = nested_dir / "report.txt"
            payload = b"nested-report\n"
            nested_file.write_bytes(payload)

            manifest_path = export_dir / "MANIFEST.sha256"
            manifest_path.write_text(f"{_sha256_bytes(payload)}  a/b/c/d/report.txt\n", encoding="utf-8")

            tight_bounds = ExportBounds(max_path_depth=4)
            with self.assertRaises(BoundsValidationError):
                list_artifacts(export_dir, bounds=tight_bounds)
            with self.assertRaises(BoundsValidationError):
                preview_artifact(export_dir, "a/b/c/d/report.txt", bounds=tight_bounds)
            with self.assertRaises(BoundsValidationError):
                verify_artifacts(export_dir, manifest_path, bounds=tight_bounds)

            exact_bounds = ExportBounds(max_path_depth=5)
            listed = list_artifacts(export_dir, bounds=exact_bounds)
            self.assertEqual([(x.rel_path, x.size_bytes) for x in listed], [("a/b/c/d/report.txt", len(payload))])
            self.assertEqual(preview_artifact(export_dir, "a/b/c/d/report.txt", bounds=exact_bounds), ["nested-report"])
            verified = verify_artifacts(export_dir, manifest_path, bounds=exact_bounds)
            self.assertEqual([(r.rel_path, r.status) for r in verified], [("a/b/c/d/report.txt", "MATCH")])


class RateAndAuditFormatterTests(unittest.TestCase):
    def test_format_jsonl_audit_records_and_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            jsonl_path = export_dir / "audit.jsonl"
            jsonl_path.write_text(
                '{"claim_id":"CLM-101","status":"FLAG","fmv_delta":142.5}\n'
                '{"claim_id":"CLM-102","status":"PASS","fmv_delta":0.0}\n'
                '{"claim_id":"CLM-103","status":"PASS","fmv_delta":12.0}\n',
                encoding="utf-8",
            )

            bounded = ExportBounds(max_preview_lines=2)
            records = format_jsonl_audit_records(export_dir, "audit.jsonl", bounds=bounded)
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0].fields["claim_id"], "CLM-101")
            self.assertIn("status=FLAG", records[0].summary)

    def test_format_jsonl_rejects_malformed_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            (export_dir / "bad.jsonl").write_text('{"ok":1}\n{not-json\n', encoding="utf-8")

            with self.assertRaises(BoundsValidationError):
                format_jsonl_audit_records(export_dir, "bad.jsonl")

    def test_format_jsonl_rejects_non_object_and_unexpected_field_types(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()

            non_object_cases = {
                "array_line.jsonl": '["CLM-101", "FLAG"]\n',
                "string_line.jsonl": '"just a string"\n',
                "int_line.jsonl": "42\n",
                "null_line.jsonl": "null\n",
            }
            for filename, content in non_object_cases.items():
                file_path = export_dir / filename
                file_path.write_text(content, encoding="utf-8")
                with self.subTest(case=filename):
                    with self.assertRaises(BoundsValidationError):
                        format_jsonl_audit_records(export_dir, filename)

            unexpected_type_cases = {
                "nested_dict_field.jsonl": '{"claim_id":"CLM-201","meta":{"nested":"bad"}}\n',
                "list_field.jsonl": '{"claim_id":"CLM-202","codes":["99213","99214"]}\n',
            }
            for filename, content in unexpected_type_cases.items():
                file_path = export_dir / filename
                file_path.write_text(content, encoding="utf-8")
                with self.subTest(case=filename):
                    with self.assertRaises(BoundsValidationError):
                        format_jsonl_audit_records(export_dir, filename)

            (export_dir / "scalars.jsonl").write_text(
                '{"claim_id":"CLM-203","flag":true,"count":3,"ratio":1.5,"note":null}\n',
                encoding="utf-8",
            )
            records = format_jsonl_audit_records(export_dir, "scalars.jsonl")
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].fields["claim_id"], "CLM-203")
            self.assertEqual(records[0].fields["flag"], "true")
            self.assertEqual(records[0].fields["count"], "3")
            self.assertEqual(records[0].fields["note"], "")

    def test_format_rate_filing_html_tables_and_row_bound(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            html = """
            <html><body>
              <table>
                <tr><th>Rating Area</th><th>Base Rate</th></tr>
                <tr><td>RA-1</td><td>$412.50</td></tr>
                <tr><td>RA-2</td><td>$438.10</td></tr>
                <tr><td>RA-3</td><td>$399.00</td></tr>
              </table>
            </body></html>
            """
            (export_dir / "rates.html").write_text(html, encoding="utf-8")

            tables = format_rate_filing_tables(
                export_dir,
                "rates.html",
                bounds=ExportBounds(max_preview_lines=2),
            )
            self.assertEqual(len(tables), 1)
            self.assertEqual(tables[0].headers, ["Rating Area", "Base Rate"])
            self.assertEqual(len(tables[0].rows), 2)
            self.assertTrue(tables[0].truncated)

            rendered = render_rate_tables_text(tables, max_lines=10)
            self.assertEqual(rendered[0], "[Table 0] Rating Area | Base Rate")
            self.assertTrue(any("truncated by bounds" in line for line in rendered))

    def test_rate_table_truncation_under_max_preview_lines_and_max_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            html = """
            <table>
              <tr><th>Area</th><th>Rate</th></tr>
              <tr><td>RA-1</td><td>$401.00</td></tr>
              <tr><td>RA-2</td><td>$402.00</td></tr>
              <tr><td>RA-3</td><td>$403.00</td></tr>
              <tr><td>RA-4</td><td>$404.00</td></tr>
            </table>
            """
            (export_dir / "paged_rates.html").write_text(html, encoding="utf-8")

            tables = format_rate_filing_tables(
                export_dir,
                "paged_rates.html",
                bounds=ExportBounds(max_preview_lines=3),
            )
            self.assertEqual(len(tables), 1)
            self.assertEqual(tables[0].rows, [
                ["RA-1", "$401.00"],
                ["RA-2", "$402.00"],
                ["RA-3", "$403.00"],
            ])
            self.assertTrue(tables[0].truncated)

            # Full rendered output for 3 rows + header + truncation notice would be 5 lines;
            # max_lines=3 caps rendered output to 3 lines.
            rendered_capped = render_rate_tables_text(tables, max_lines=3)
            self.assertEqual(
                rendered_capped,
                [
                    "[Table 0] Area | Rate",
                    "  RA-1 | $401.00",
                    "  RA-2 | $402.00",
                ],
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                rc = cli_main([
                    "--export-dir",
                    str(export_dir),
                    "--max-preview-lines",
                    "3",
                    "format-rates",
                    "--file",
                    "paged_rates.html",
                    "--max-lines",
                    "3",
                ])

            self.assertEqual(rc, 0)
            self.assertEqual(stderr_buf.getvalue(), "")
            self.assertEqual(
                stdout_buf.getvalue().strip().splitlines(),
                [
                    "[Table 0] Area | Rate",
                    "  RA-1 | $401.00",
                    "  RA-2 | $402.00",
                ],
            )

    def test_multi_table_rendering_and_line_budget_allocation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            html = """
            <table>
              <tr><th>Area</th><th>Rate</th></tr>
              <tr><td>RA-1</td><td>$410.00</td></tr>
              <tr><td>RA-2</td><td>$420.00</td></tr>
            </table>
            <table>
              <tr><th>Plan</th><th>Premium</th></tr>
              <tr><td>Silver 70</td><td>$380.00</td></tr>
              <tr><td>Gold 80</td><td>$450.00</td></tr>
            </table>
            """
            (export_dir / "multi_rates.html").write_text(html, encoding="utf-8")

            tables = format_rate_filing_tables(export_dir, "multi_rates.html")
            self.assertEqual(len(tables), 2)

            # Budget of 5 lines covers Table 0 (header + 2 rows = 3 lines)
            # and spills into Table 1 (header + 1 row = 2 lines).
            rendered_five = render_rate_tables_text(tables, max_lines=5)
            self.assertEqual(
                rendered_five,
                [
                    "[Table 0] Area | Rate",
                    "  RA-1 | $410.00",
                    "  RA-2 | $420.00",
                    "[Table 1] Plan | Premium",
                    "  Silver 70 | $380.00",
                ],
            )

            # Budget of 3 lines stops right after Table 0's second row without starting Table 1.
            rendered_three = render_rate_tables_text(tables, max_lines=3)
            self.assertEqual(
                rendered_three,
                [
                    "[Table 0] Area | Rate",
                    "  RA-1 | $410.00",
                    "  RA-2 | $420.00",
                ],
            )

    def test_headerless_and_empty_rate_tables_formatting_and_rendering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            html = """
            <table>
              <tr><td>RA-1</td><td>$415.00</td></tr>
              <tr><td>RA-2</td><td>$425.00</td></tr>
            </table>
            <table>
              <tr><th>Plan</th><th>Premium</th></tr>
            </table>
            <table></table>
            """
            (export_dir / "edge_tables.html").write_text(html, encoding="utf-8")

            tables = format_rate_filing_tables(export_dir, "edge_tables.html")
            self.assertEqual(len(tables), 3)

            self.assertEqual(tables[0].headers, [])
            self.assertEqual(tables[0].rows, [["RA-1", "$415.00"], ["RA-2", "$425.00"]])
            self.assertFalse(tables[0].truncated)

            self.assertEqual(tables[1].headers, ["Plan", "Premium"])
            self.assertEqual(tables[1].rows, [])
            self.assertFalse(tables[1].truncated)

            self.assertEqual(tables[2].headers, [])
            self.assertEqual(tables[2].rows, [])
            self.assertFalse(tables[2].truncated)

            rendered = render_rate_tables_text(tables, max_lines=20)
            self.assertEqual(
                rendered,
                [
                    "[Table 0]",
                    "  RA-1 | $415.00",
                    "  RA-2 | $425.00",
                    "[Table 1] Plan | Premium",
                    "[Table 2]",
                ],
            )

    def test_nested_tables_do_not_corrupt_outer_table(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            html = """
            <table>
              <tr><th>Plan</th><th>Detail</th></tr>
              <tr>
                <td>PPO Silver</td>
                <td>
                  <table>
                    <tr><td>Inner A</td><td>Inner B</td></tr>
                  </table>
                </td>
              </tr>
              <tr><td>HMO Bronze</td><td>$320.00</td></tr>
            </table>
            """
            (export_dir / "nested.html").write_text(html, encoding="utf-8")

            tables = format_rate_filing_tables(export_dir, "nested.html")
            self.assertEqual(len(tables), 1)
            self.assertEqual(tables[0].headers, ["Plan", "Detail"])
            self.assertEqual(len(tables[0].rows), 2)
            self.assertEqual(tables[0].rows[1], ["HMO Bronze", "$320.00"])

    def test_unclosed_tags_handled_without_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()
            html = """
            <table>
              <tr><th>Area</th><th>Rate
              <tr><td>RA-4</td><td>$455.00
            """
            (export_dir / "unclosed.html").write_text(html, encoding="utf-8")

            tables = format_rate_filing_tables(export_dir, "unclosed.html")
            self.assertEqual(len(tables), 1)
            self.assertEqual(tables[0].headers, ["Area", "Rate"])
            self.assertEqual(tables[0].rows, [["RA-4", "$455.00"]])

    def test_control_characters_sanitized_in_preview_jsonl_and_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()

            (export_dir / "raw.txt").write_text("line\x00one\x07bell\x1besc\x7fdel", encoding="utf-8")
            preview = preview_artifact(export_dir, "raw.txt")
            self.assertEqual(preview, ["line?one?bell?esc?del"])

            (export_dir / "ctrl.jsonl").write_text(
                '{"note":"clean\x00\x07\x1b\x7fval"}\n',
                encoding="utf-8",
            )
            records = format_jsonl_audit_records(export_dir, "ctrl.jsonl")
            self.assertEqual(records[0].fields["note"], "clean????val")
            self.assertNotIn("\x00", records[0].summary)
            self.assertNotIn("\x1b", records[0].summary)

            (export_dir / "ctrl_table.html").write_text(
                "<table><tr><th>Col\x00</th></tr><tr><td>Val\x07\x7f</td></tr></table>",
                encoding="utf-8",
            )
            tables = format_rate_filing_tables(export_dir, "ctrl_table.html")
            self.assertEqual(tables[0].headers, ["Col?"])
            self.assertEqual(tables[0].rows, [["Val??"]])

    def test_max_file_bytes_enforced_across_viewer_functions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "export"
            export_dir.mkdir()

            (export_dir / "oversized.txt").write_text("0123456789ABCDEF", encoding="utf-8")
            (export_dir / "oversized.jsonl").write_text('{"k":"0123456789ABCDEF"}\n', encoding="utf-8")
            (export_dir / "oversized.html").write_text(
                "<table><tr><th>H</th></tr><tr><td>0123456789ABCDEF</td></tr></table>",
                encoding="utf-8",
            )

            small_bounds = ExportBounds(max_file_bytes=12)
            with self.assertRaises(BoundsValidationError):
                list_artifacts(export_dir, bounds=small_bounds)
            with self.assertRaises(BoundsValidationError):
                preview_artifact(export_dir, "oversized.txt", bounds=small_bounds)
            with self.assertRaises(BoundsValidationError):
                format_jsonl_audit_records(export_dir, "oversized.jsonl", bounds=small_bounds)
            with self.assertRaises(BoundsValidationError):
                format_rate_filing_tables(export_dir, "oversized.html", bounds=small_bounds)


if __name__ == "__main__":
    unittest.main()
