#!/usr/bin/env python3
"""Atomically write a manifest file with fsync durability and mount guards.

The payload file is fsynced strictly (durability must fail loudly), while
fchmod and the parent-directory fsync tolerate the errno values that
non-POSIX mounts (exFAT/FAT32 USB-C, FUSE, Android sdcardfs) return instead
of weakening behaviour on real POSIX filesystems.

Usage:
    atomic_manifest_fsync.py <target-path> < lines
"""

import errno
import os
import sys
import tempfile

_CHMOD_IGNORED_ERRNOS = {
    code
    for code in (
        getattr(errno, "EPERM", None),
        getattr(errno, "EOPNOTSUPP", None),
        getattr(errno, "ENOTSUP", None),
        getattr(errno, "EINVAL", None),
    )
    if code is not None
}

_DIR_FSYNC_IGNORED_ERRNOS = {
    code
    for code in (
        getattr(errno, "EPERM", None),
        getattr(errno, "EOPNOTSUPP", None),
        getattr(errno, "ENOTSUP", None),
        getattr(errno, "EINVAL", None),
        getattr(errno, "EBADF", None),
        getattr(errno, "EROFS", None),
    )
    if code is not None
}


def _try_fchmod(fd: int, mode: int, target_abs: str) -> None:
    try:
        os.fchmod(fd, mode)
    except OSError as exc:
        if exc.errno in _CHMOD_IGNORED_ERRNOS:
            print(
                f"manifest: fchmod 0o{mode:o} skipped on mount for {target_abs}: {exc.strerror}",
                file=sys.stderr,
            )
            return
        raise


def _try_dir_fsync(parent_dir: str) -> None:
    dir_fd = -1
    try:
        dir_fd = os.open(parent_dir, os.O_RDONLY)
    except OSError as exc:
        if exc.errno in _DIR_FSYNC_IGNORED_ERRNOS:
            return
        raise
    try:
        os.fsync(dir_fd)
    except OSError as exc:
        if exc.errno in _DIR_FSYNC_IGNORED_ERRNOS:
            return
        raise
    finally:
        os.close(dir_fd)


def atomic_write_manifest_fsync(target_path: str, lines: list[str]) -> None:
    target_abs = os.path.abspath(target_path)
    parent_dir = os.path.dirname(target_abs)

    if os.path.islink(target_abs):
        raise RuntimeError(f"Refusing symlinked target: {target_abs}")

    os.makedirs(parent_dir, mode=0o700, exist_ok=True)
    payload = ("".join(f"{line.rstrip()}\n" for line in lines)).encode("utf-8")

    fd, tmp_path = tempfile.mkstemp(prefix=".MANIFEST.sha256.", suffix=".tmp", dir=parent_dir)
    try:
        _try_fchmod(fd, 0o600, target_abs)
        view = memoryview(payload)
        written = 0
        while written < len(payload):
            written += os.write(fd, view[written:])
        os.fsync(fd)
        os.close(fd)
        fd = -1

        os.replace(tmp_path, target_abs)
        tmp_path = ""

        _try_dir_fsync(parent_dir)
    except Exception:
        if fd >= 0:
            os.close(fd)
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"usage: {os.path.basename(sys.argv[0])} <target-path>", file=sys.stderr)
        raise SystemExit(2)
    dest = sys.argv[1]
    manifest_lines = [line for line in sys.stdin.read().splitlines() if line.strip()]
    atomic_write_manifest_fsync(dest, manifest_lines)
