"""Exit-code taxonomy tests for scripts/linux/run_probe.sh."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts" / "linux" / "run_probe.sh"

FAKE_PROBE = (
    "import json, os, sys\n"
    "print(json.dumps({'url': sys.argv[1], "
    "'cache_control': os.environ.get('FAKE_CC', 'no-store')}))\n"
    "sys.exit(int(os.environ.get('FAKE_RC', '0')))\n"
)


class RunProbeTaxonomyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.probe = self.dir / "fake_probe.py"
        self.probe.write_text(FAKE_PROBE, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, *args: str, **env: str) -> int:
        merged = dict(os.environ, PROBE_SCRIPT=str(self.probe), **env)
        return subprocess.run(
            ["bash", str(WRAPPER), *args],
            capture_output=True,
            text=True,
            env=merged,
            stdin=subprocess.DEVNULL,
            timeout=30,
        ).returncode

    def test_ok_is_0(self) -> None:
        self.assertEqual(self._run("http://x"), 0)

    def test_missing_cache_control_is_2(self) -> None:
        self.assertEqual(self._run("http://x", FAKE_CC=""), 2)

    def test_expect_mismatch_is_2(self) -> None:
        self.assertEqual(
            self._run("http://x", EXPECT_CACHE_CONTROL="max-age"), 2
        )

    def test_expect_match_is_case_insensitive(self) -> None:
        self.assertEqual(
            self._run("http://x", FAKE_CC="No-Store", EXPECT_CACHE_CONTROL="no-store"), 0
        )

    def test_unreachable_is_1(self) -> None:
        self.assertEqual(self._run("http://x", FAKE_RC="1"), 1)

    def test_http_error_is_3(self) -> None:
        self.assertEqual(self._run("http://x", FAKE_RC="3"), 3)

    def test_tls_error_is_4(self) -> None:
        self.assertEqual(self._run("http://x", FAKE_RC="4"), 4)

    def test_internal_error_is_70(self) -> None:
        self.assertEqual(self._run("http://x", FAKE_RC="99"), 70)

    def test_usage_is_64(self) -> None:
        self.assertEqual(self._run("--bogus"), 64)

    def test_unreadable_probe_script_is_1(self) -> None:
        merged = dict(os.environ, PROBE_SCRIPT=str(self.dir / "missing.py"))
        returncode = subprocess.run(
            ["bash", str(WRAPPER), "http://x"],
            capture_output=True,
            env=merged,
            stdin=subprocess.DEVNULL,
        ).returncode
        self.assertEqual(returncode, 1)

    def test_file_input_tolerates_crlf_and_comments(self) -> None:
        url_file = self.dir / "urls.txt"
        url_file.write_bytes(b"http://x\r\n\r\n# comment\r\n")
        self.assertEqual(self._run("--file", str(url_file)), 0)

    def test_end_of_options_accepts_dash_prefixed_url(self) -> None:
        self.assertEqual(self._run("--", "http://x"), 0)


if __name__ == "__main__":
    unittest.main()
