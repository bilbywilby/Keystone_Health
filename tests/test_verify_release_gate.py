"""Tests for scripts/verify_release_gate.py exit-code contract."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts/verify_release_gate.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class VerifyReleaseGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gate = _load_module("verify_release_gate", SCRIPT)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="release_gate_")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

        # Minimal repo: one tracked file + its manifest entry.
        self.repo = self.root / "repo"
        self.repo.mkdir()
        payload = b"hello pond\n"
        (self.repo / "a.txt").write_bytes(payload)
        (self.repo / "MANIFEST.sha256").write_text(f"{_sha(payload)}  a.txt\n", encoding="utf-8")

        # Provenance with one valid entry (suppression consistent with count).
        self.prov = self.root / "provenance.jsonl"
        self.prov.write_text(
            json.dumps(
                {
                    "timestamp_utc": "2026-12-23T00:00:00+00:00",
                    "curated_count": 5,
                    "quarantined_count": 0,
                    "small_cell_suppressed": False,
                }
            )
            + "\n",
            encoding="utf-8",
        )

        # APK artifact.
        self.apk_bytes = b"fake apk content"
        self.apk = self.root / "app.apk"
        self.apk.write_bytes(self.apk_bytes)
        self.apk_sha = _sha(self.apk_bytes)

    def _run(self, *extra: str) -> int:
        argv = [
            "--repo-root", str(self.repo),
            "--provenance", str(self.prov),
            "--apk", str(self.apk),
            *extra,
        ]
        return self.gate.main(argv)

    def test_all_gates_pass_returns_0(self) -> None:
        self.assertEqual(self._run("--apk-sha256", self.apk_sha), 0)

    def test_apk_digest_mismatch_returns_1(self) -> None:
        self.assertEqual(self._run("--apk-sha256", "0" * 64), 1)

    def test_invalid_expected_digest_format_returns_1(self) -> None:
        self.assertEqual(self._run("--apk-sha256", "not-a-digest"), 1)

    def test_missing_provenance_returns_2(self) -> None:
        self.prov = self.root / "does-not-exist.jsonl"
        self.assertEqual(self._run(), 2)

    def test_symlink_apk_returns_2(self) -> None:
        real = self.root / "real.apk"
        real.write_bytes(self.apk_bytes)
        link = self.root / "link.apk"
        os.symlink(real, link)
        self.apk = link
        self.assertEqual(self._run(), 2)

    def test_nan_provenance_returns_1(self) -> None:
        line = '{"timestamp_utc": "2026-12-23T00:00:00+00:00", "curated_count": NaN, "quarantined_count": 0, "small_cell_suppressed": false}\n'
        self.prov.write_text(line, encoding="utf-8")
        self.assertEqual(self._run(), 1)

    def test_suppression_invariant_returns_1(self) -> None:
        self.prov.write_text(
            json.dumps(
                {
                    "timestamp_utc": "2026-12-23T00:00:00+00:00",
                    "curated_count": 2,
                    "quarantined_count": 0,
                    "small_cell_suppressed": False,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        self.assertEqual(self._run(), 1)

    def test_non_monotonic_timestamp_returns_1(self) -> None:
        rows = [
            {"timestamp_utc": "2026-12-23T01:00:00+00:00", "curated_count": 5, "quarantined_count": 0, "small_cell_suppressed": False},
            {"timestamp_utc": "2026-12-23T00:00:00+00:00", "curated_count": 5, "quarantined_count": 0, "small_cell_suppressed": False},
        ]
        self.prov.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(self._run(), 1)

    def test_manifest_digest_mismatch_returns_1(self) -> None:
        (self.repo / "a.txt").write_text("tampered\n", encoding="utf-8")
        self.assertEqual(self._run(), 1)

    def test_manifest_extra_entry_returns_1(self) -> None:
        (self.repo / "a.txt").unlink()
        self.assertEqual(self._run(), 1)

    def test_json_report_mode_marks_failure(self) -> None:
        import contextlib
        import io

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = self._run("--apk-sha256", "0" * 64, "--json")
        self.assertEqual(code, 1)
        report = json.loads(buf.getvalue())
        self.assertFalse(report["passed"])
        self.assertEqual(report["exit_code"], 1)
        self.assertEqual(report["gates"]["apk"]["status"], "fail")
        self.assertEqual(report["gates"]["provenance"]["status"], "pass")


if __name__ == "__main__":
    unittest.main(verbosity=2)
