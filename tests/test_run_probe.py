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


# --- HTTP integration cases (adapted to the e8469c4 taxonomy) ---
import functools
import http.server
import socket
import threading


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _ProbeHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        routes = {
            "/ok-cached": (200, b"ok-cached", {"Cache-Control": "public, max-age=300"}),
            "/ok-no-cache": (200, b"ok-no-cache", {}),
            "/http-404": (404, b"not-found", {}),
            "/http-503": (503, b"unavailable", {}),
        }
        status, body, headers = routes.get(self.path, (400, b"unknown", {}))
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


class RunProbeHttpIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(_ProbeHandler)
        )
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5.0)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        merged = dict(os.environ, **env)
        return subprocess.run(
            ["bash", str(WRAPPER), *args],
            capture_output=True,
            text=True,
            env=merged,
            stdin=subprocess.DEVNULL,
            timeout=30,
        )

    def test_ok_with_matching_cache_expectation(self) -> None:
        res = self._run(
            f"{self.base_url}/ok-cached",
            REQUIRE_CACHE_CONTROL="1",
            EXPECT_CACHE_CONTROL="max-age=300",
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("PROBE_OK", res.stdout)
        self.assertIn("ok=1 failed=0 exit=0", res.stderr)

    def test_missing_cache_control_is_2(self) -> None:
        res = self._run(f"{self.base_url}/ok-no-cache", REQUIRE_CACHE_CONTROL="1")
        self.assertEqual(res.returncode, 2, msg=res.stderr)
        self.assertIn("PROBE_MISSING_CACHE_CONTROL", res.stderr)

    def test_cache_mismatch_is_2(self) -> None:
        res = self._run(
            f"{self.base_url}/ok-cached",
            REQUIRE_CACHE_CONTROL="1",
            EXPECT_CACHE_CONTROL="max-age=999",
        )
        self.assertEqual(res.returncode, 2, msg=res.stderr)
        self.assertIn("PROBE_CACHE_MISMATCH", res.stderr)

    def test_http_error_is_3(self) -> None:
        res = self._run(f"{self.base_url}/http-404")
        self.assertEqual(res.returncode, 3, msg=res.stderr)
        self.assertIn("PROBE_HTTP_ERROR", res.stderr)
        self.assertIn("rc=3", res.stderr)

    def test_mixed_cache_violation_and_unreachable_prefers_2(self) -> None:
        url_file = self.dir / "mixed.txt"
        url_file.write_text(
            f"{self.base_url}/ok-no-cache\nhttp://127.0.0.1:{_free_port()}/down\n",
            encoding="utf-8",
        )
        res = self._run("--file", str(url_file), REQUIRE_CACHE_CONTROL="1")
        self.assertEqual(res.returncode, 2, msg=res.stderr)
        self.assertIn("PROBE_MISSING_CACHE_CONTROL", res.stderr)
        self.assertIn("PROBE_UNREACHABLE", res.stderr)
        self.assertIn("total=2 ok=0 failed=2 exit=2", res.stderr)

    def test_mixed_http_error_dominates_unreachable(self) -> None:
        url_file = self.dir / "mixed2.txt"
        url_file.write_text(
            f"{self.base_url}/http-503\nhttp://127.0.0.1:{_free_port()}/down\n",
            encoding="utf-8",
        )
        res = self._run("--file", str(url_file))
        self.assertEqual(res.returncode, 3, msg=res.stderr)
        self.assertIn("PROBE_HTTP_ERROR", res.stderr)
        self.assertIn("PROBE_UNREACHABLE", res.stderr)
        self.assertIn("exit=3", res.stderr)
