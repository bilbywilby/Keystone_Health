"""Tests for the zero-dependency secret scanner."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import secret_scan  # noqa: E402

AWS_KEY = "AKIA" + "1234567890ABCDEF"
PEM_HEADER = "-----BEGIN RSA PRIVATE KEY-----"  # nosecret
ENTROPY_VALUE = "aB3xK9mQ2pL7vN4rT8wZ1cD5f"


class ScanTextTests(unittest.TestCase):
    def test_detects_structured_patterns(self) -> None:
        text = f"aws = {AWS_KEY}\nkey = {PEM_HEADER}\n"
        findings = secret_scan.scan_text("sample.txt", text)
        rules = {f["rule"] for f in findings}
        self.assertIn("aws_access_key", rules)
        self.assertIn("pem_private_key", rules)
        for finding in findings:
            self.assertEqual(len(str(finding["fingerprint"])), 16)
            self.assertNotIn(AWS_KEY, str(finding["match"]))

    def test_placeholder_is_ignored(self) -> None:
        findings = secret_scan.scan_text("a.txt", f"aws = {AWS_KEY} # example value\n")
        self.assertEqual(findings, [])

    def test_inline_suppression(self) -> None:
        findings = secret_scan.scan_text("a.txt", f"aws = {AWS_KEY} # nosecret\n")
        self.assertEqual(findings, [])

    def test_entropy_assignment_and_opt_out(self) -> None:
        line = f'api_key = "{ENTROPY_VALUE}"'
        with_entropy = secret_scan.scan_text("a.txt", line)
        without_entropy = secret_scan.scan_text("a.txt", line, entropy=False)
        self.assertIn("high_entropy_assignment", {f["rule"] for f in with_entropy})
        self.assertEqual(without_entropy, [])

    def test_benign_hash_and_uuid_not_entropy_flagged(self) -> None:
        text = (
            'password = "123e4567-e89b-12d3-a456-426614174000"\n'
            'secret_key = "0123456789abcdef0123456789abcdef"\n'
        )
        self.assertEqual(secret_scan.scan_text("a.txt", text), [])

    def test_fingerprint_is_stable_across_line_numbers(self) -> None:
        one = secret_scan.scan_text("a.txt", f"aws = {AWS_KEY}\n")
        two = secret_scan.scan_text("a.txt", f"# header\n\naws = {AWS_KEY}\n")
        self.assertEqual(one[0]["fingerprint"], two[0]["fingerprint"])


class ScanPathTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_scans_tree_and_skips_git_binary_and_oversized(self) -> None:
        (self.root / "src").mkdir()
        (self.root / "src" / "leak.txt").write_text(f"aws = {AWS_KEY}\n", encoding="utf-8")
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text(f"aws = {AWS_KEY}\n", encoding="utf-8")
        (self.root / "blob.bin").write_bytes(b"\x00\x01" + AWS_KEY.encode())

        with mock.patch.object(secret_scan, "MAX_FILE_BYTES", 50):
            (self.root / "big.txt").write_text(
                f"aws = {AWS_KEY}\n" + "x" * 80, encoding="utf-8"
            )
            findings = secret_scan.scan_path(self.root)

        paths = {f["path"] for f in findings}
        self.assertIn("src/leak.txt", paths)
        self.assertNotIn(".git/config", paths)
        self.assertNotIn("blob.bin", paths)
        self.assertNotIn("big.txt", paths)

    def test_baseline_round_trip(self) -> None:
        (self.root / "leak.txt").write_text(f"aws = {AWS_KEY}\n", encoding="utf-8")
        findings = secret_scan.scan_path(self.root)
        baseline_path = self.root / "baseline.json"
        secret_scan._write_baseline(baseline_path, findings)
        self.assertEqual(
            secret_scan._load_baseline(baseline_path),
            {str(findings[0]["fingerprint"])},
        )


class MainCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, *argv: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = secret_scan.main(list(argv))
        return code, buffer.getvalue()

    def test_clean_tree_exits_zero(self) -> None:
        (self.root / "ok.txt").write_text("nothing to see\n", encoding="utf-8")
        code, out = self._run(str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("no findings", out)

    def test_findings_exit_one_and_json_sarif_shapes(self) -> None:
        (self.root / "leak.txt").write_text(f"aws = {AWS_KEY}\n", encoding="utf-8")

        code, out = self._run(str(self.root), "--format", "json")
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertEqual(payload["count"], 1)

        code, out = self._run(str(self.root), "--format", "sarif")
        self.assertEqual(code, 1)
        sarif = json.loads(out)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(sarif["runs"][0]["results"]), 1)

    def test_baseline_suppresses_existing_findings(self) -> None:
        (self.root / "leak.txt").write_text(f"aws = {AWS_KEY}\n", encoding="utf-8")
        baseline = self.root / "baseline.json"
        self._run(str(self.root), "--write-baseline", str(baseline))
        code, _ = self._run(str(self.root), "--baseline", str(baseline))
        self.assertEqual(code, 0)

    def test_missing_root_exits_two(self) -> None:
        code, _ = self._run(str(self.root / "missing"))
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
