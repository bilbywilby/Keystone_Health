"""Tests for scripts/atomic_manifest_fsync.py.

Covers the POSIX happy path, the mount-capability errno guards
(fchmod and directory fsync), strict file fsync, temp cleanup and the CLI.
"""

import errno
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.atomic_manifest_fsync import atomic_write_manifest_fsync

DIGEST = "0" * 64
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "atomic_manifest_fsync.py"


class AtomicManifestFsyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="manifest_fsync_test_")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.target = self.root / "MANIFEST.sha256"

    def _leftovers(self) -> list[str]:
        return sorted(
            p.name for p in self.root.iterdir() if p.name.startswith(".MANIFEST.sha256.")
        )

    def test_writes_lines_with_0600_on_posix(self) -> None:
        atomic_write_manifest_fsync(
            str(self.target), [f"{DIGEST}  backups/a.bundle   "]
        )
        self.assertEqual(f"{DIGEST}  backups/a.bundle\n", self.target.read_text())
        self.assertEqual(0o600, self.target.stat().st_mode & 0o777)
        self.assertEqual([], self._leftovers())

    def test_fchmod_permission_error_is_ignored(self) -> None:
        with mock.patch("os.fchmod", side_effect=OSError(errno.EPERM, "not permitted")):
            atomic_write_manifest_fsync(str(self.target), [f"{DIGEST}  backups/a.bundle"])
        self.assertEqual(f"{DIGEST}  backups/a.bundle\n", self.target.read_text())

    def test_fchmod_other_error_propagates_and_cleans_temp(self) -> None:
        with mock.patch("os.fchmod", side_effect=OSError(errno.EIO, "i/o error")):
            with self.assertRaises(OSError):
                atomic_write_manifest_fsync(str(self.target), ["x"])
        self.assertFalse(self.target.exists())
        self.assertEqual([], self._leftovers())

    def test_file_fsync_is_mandatory(self) -> None:
        with mock.patch("os.fsync", side_effect=OSError(errno.ENOSPC, "no space")):
            with self.assertRaises(OSError):
                atomic_write_manifest_fsync(str(self.target), ["x"])
        self.assertEqual([], self._leftovers())

    def _flaky_fsync(self, second_call_errno: int):
        real_fsync = os.fsync
        calls: list[int] = []

        def flaky(fd: int) -> None:
            calls.append(fd)
            if len(calls) == 2:
                raise OSError(second_call_errno, os.strerror(second_call_errno))
            real_fsync(fd)

        return flaky, calls

    def test_directory_fsync_mount_errors_are_ignored(self) -> None:
        flaky, calls = self._flaky_fsync(errno.EINVAL)
        with mock.patch("os.fsync", side_effect=flaky):
            atomic_write_manifest_fsync(str(self.target), ["x"])
        self.assertEqual(2, len(calls))
        self.assertTrue(self.target.exists())

    def test_directory_fsync_real_error_propagates(self) -> None:
        flaky, calls = self._flaky_fsync(errno.EIO)
        with mock.patch("os.fsync", side_effect=flaky):
            with self.assertRaises(OSError):
                atomic_write_manifest_fsync(str(self.target), ["x"])
        self.assertEqual(2, len(calls))
        # The rename happened before the directory sync was attempted.
        self.assertTrue(self.target.exists())

    def test_refuses_symlinked_target(self) -> None:
        real = self.root / "real.txt"
        real.write_text("x", encoding="utf-8")
        link = self.root / "link.sha256"
        link.symlink_to(real)
        with self.assertRaises(RuntimeError):
            atomic_write_manifest_fsync(str(link), ["x"])
        self.assertEqual("x", real.read_text())

    def test_cli_roundtrip(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.target)],
            input=f"{DIGEST}  backups/sample.bundle\n",
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertEqual(f"{DIGEST}  backups/sample.bundle\n", self.target.read_text())

    def test_cli_requires_exactly_one_argument(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input="",
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(2, proc.returncode)


if __name__ == "__main__":
    unittest.main()
