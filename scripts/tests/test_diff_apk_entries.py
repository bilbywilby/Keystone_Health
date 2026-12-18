#!/usr/bin/env python3
"""Zero-dependency unittest suite for the APK metadata & SHA-256 diff script.

Loads the diff script via importlib so it can be run directly in Termux or
CI without requiring package installation or a fixed module filename.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path


def _load_diff_module() -> object:
    env_path = os.environ.get("APK_DIFF_SCRIPT")
    candidates: list[Path] = []
    if env_path:
        candidates.append(Path(env_path))
    here = Path(__file__).resolve().parent
    candidates.extend([
        here / "diff_apk_entries.py",
        here.parent / "diff_apk_entries.py",
        here / "apk_diff.py",
        Path.cwd() / "diff_apk_entries.py",
    ])

    for candidate in candidates:
        if candidate.is_file():
            spec = importlib.util.spec_from_file_location("diff_apk_entries", candidate)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                sys.modules["diff_apk_entries"] = module
                spec.loader.exec_module(module)
                return module

    raise FileNotFoundError(
        "Unable to locate APK diff script; set APK_DIFF_SCRIPT to its path."
    )


def _write_apk(
    path: Path,
    entries: list[tuple[str, bytes, tuple[int, int, int, int, int, int], int, int]],
) -> None:
    """Create a synthetic APK zip with explicit metadata per entry.

    Each tuple is: (arcname, content, date_time, compress_type, external_attr).
    """
    with zipfile.ZipFile(path, "w") as zf:
        for arcname, content, dt, compress_type, external_attr in entries:
            info = zipfile.ZipInfo(filename=arcname, date_time=dt)
            info.compress_type = compress_type
            info.external_attr = external_attr
            zf.writestr(info, content)


def _posix_attr(mode: int) -> int:
    return (mode & 0o7777) << 16


class TestApkEntryDiff(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load_diff_module()

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="apk_diff_test_")
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_cli(self, args: list[str]) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = self.mod.main(args)
        return rc, out.getvalue(), err.getvalue()

    def test_identical_apks_ignore_signing_blocks(self) -> None:
        dt = (2026, 1, 15, 12, 0, 0)
        base_entries = [
            ("AndroidManifest.xml", b"<manifest/>", dt, zipfile.ZIP_DEFLATED, _posix_attr(0o644)),
            ("lib/arm64-v8a/libchaquopy.so", b"\x7fELF", dt, zipfile.ZIP_STORED, _posix_attr(0o755)),
        ]
        apk_a = self.root / "a.apk"
        apk_b = self.root / "b.apk"
        _write_apk(
            apk_a,
            base_entries
            + [
                ("META-INF/MANIFEST.MF", b"sig-a", dt, zipfile.ZIP_DEFLATED, _posix_attr(0o644)),
                ("META-INF/CERT.RSA", b"rsa-a", dt, zipfile.ZIP_STORED, _posix_attr(0o644)),
            ],
        )
        _write_apk(
            apk_b,
            base_entries
            + [
                ("META-INF/MANIFEST.MF", b"sig-b", dt, zipfile.ZIP_DEFLATED, _posix_attr(0o644)),
                ("META-INF/CERT.EC", b"ec-b", dt, zipfile.ZIP_STORED, _posix_attr(0o644)),
            ],
        )

        report = self.mod.compare_apks(apk_a, apk_b, ignore_signing=True)
        self.assertTrue(report["matches"])
        self.assertEqual(report["entry_count_a"], 2)
        self.assertEqual(report["entry_count_b"], 2)
        self.assertEqual(report["sha256_mismatches"], [])
        self.assertEqual(report["timestamp_diffs"], [])
        self.assertEqual(report["mode_diffs"], [])
        self.assertEqual(report["compression_diffs"], [])

        rc, stdout, _ = self._run_cli([str(apk_a), str(apk_b), "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(stdout)
        self.assertTrue(parsed["gate_matches"])

    def test_include_signing_detects_signing_drift(self) -> None:
        dt = (2026, 1, 15, 12, 0, 0)
        apk_a = self.root / "a.apk"
        apk_b = self.root / "b.apk"
        _write_apk(
            apk_a,
            [("META-INF/CERT.RSA", b"cert-1", dt, zipfile.ZIP_STORED, _posix_attr(0o644))],
        )
        _write_apk(
            apk_b,
            [("META-INF/CERT.RSA", b"cert-2", dt, zipfile.ZIP_STORED, _posix_attr(0o644))],
        )

        rc, stdout, _ = self._run_cli(
            [str(apk_a), str(apk_b), "--include-signing", "--json"]
        )
        self.assertEqual(rc, 1)
        parsed = json.loads(stdout)
        self.assertEqual(len(parsed["sha256_mismatches"]), 1)
        self.assertEqual(parsed["sha256_mismatches"][0]["entry"], "META-INF/CERT.RSA")

    def test_sha256_mismatch_cannot_be_bypassed_by_ignore_flags(self) -> None:
        dt = (2026, 2, 1, 0, 0, 0)
        apk_a = self.root / "a.apk"
        apk_b = self.root / "b.apk"
        _write_apk(
            apk_a,
            [("assets/app.py", b"print(1)\n", dt, zipfile.ZIP_DEFLATED, _posix_attr(0o644))],
        )
        _write_apk(
            apk_b,
            [("assets/app.py", b"print(2)\n", dt, zipfile.ZIP_DEFLATED, _posix_attr(0o644))],
        )

        rc, stdout, _ = self._run_cli([
            str(apk_a),
            str(apk_b),
            "--ignore-timestamps",
            "--ignore-modes",
            "--ignore-compression",
            "--json",
        ])
        self.assertEqual(rc, 1)
        parsed = json.loads(stdout)
        self.assertFalse(parsed["gate_matches"])
        self.assertEqual(len(parsed["sha256_mismatches"]), 1)

    def test_timestamp_mode_and_compression_diffs_and_gate_flags(self) -> None:
        apk_a = self.root / "a.apk"
        apk_b = self.root / "b.apk"
        _write_apk(
            apk_a,
            [
                (
                    "assets/module.py",
                    b"x = 1\n",
                    (2026, 1, 1, 0, 0, 0),
                    zipfile.ZIP_STORED,
                    _posix_attr(0o644),
                )
            ],
        )
        _write_apk(
            apk_b,
            [
                (
                    "assets/module.py",
                    b"x = 1\n",
                    (2026, 6, 15, 8, 30, 0),
                    zipfile.ZIP_DEFLATED,
                    _posix_attr(0o755),
                )
            ],
        )

        # Strict gate fails on all three metadata diffs
        rc, stdout, _ = self._run_cli([str(apk_a), str(apk_b), "--json"])
        self.assertEqual(rc, 1)
        report = json.loads(stdout)
        self.assertEqual(report["sha256_mismatches"], [])
        self.assertEqual(len(report["timestamp_diffs"]), 1)
        self.assertEqual(len(report["mode_diffs"]), 1)
        self.assertEqual(len(report["compression_diffs"]), 1)
        self.assertFalse(report["gate_matches"])

        # Partial ignore flags still fail while remaining diffs are active
        rc, _, _ = self._run_cli([
            str(apk_a),
            str(apk_b),
            "--ignore-timestamps",
            "--ignore-modes",
        ])
        self.assertEqual(rc, 1)

        # Ignoring all three metadata categories passes the gate
        rc, stdout, _ = self._run_cli([
            str(apk_a),
            str(apk_b),
            "--ignore-timestamps",
            "--ignore-modes",
            "--ignore-compression",
            "--json",
        ])
        self.assertEqual(rc, 0)
        relaxed = json.loads(stdout)
        self.assertTrue(relaxed["gate_matches"])
        self.assertFalse(relaxed["matches"])

    def test_missing_entries_and_missing_apk_exit_codes(self) -> None:
        dt = (2026, 3, 1, 0, 0, 0)
        apk_a = self.root / "a.apk"
        apk_b = self.root / "b.apk"
        _write_apk(
            apk_a,
            [
                ("only_a.txt", b"a", dt, zipfile.ZIP_STORED, 0),
                ("shared.txt", b"s", dt, zipfile.ZIP_STORED, 0),
            ],
        )
        _write_apk(
            apk_b,
            [
                ("shared.txt", b"s", dt, zipfile.ZIP_STORED, 0),
                ("only_b.txt", b"b", dt, zipfile.ZIP_STORED, 0),
            ],
        )

        rc, stdout, _ = self._run_cli([str(apk_a), str(apk_b), "--json"])
        self.assertEqual(rc, 1)
        report = json.loads(stdout)
        self.assertEqual(report["only_in_a"], ["only_a.txt"])
        self.assertEqual(report["only_in_b"], ["only_b.txt"])

        rc_missing, _, stderr_missing = self._run_cli(
            [str(apk_a), str(self.root / "does_not_exist.apk")]
        )
        self.assertEqual(rc_missing, 2)
        self.assertIn("missing APK", stderr_missing)


if __name__ == "__main__":
    unittest.main()
