#!/usr/bin/env python3
"""Atomic/locked wrapper around scripts/build_dispute_packet.py (stdlib-only)."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REAL = REPO / "scripts" / "build_dispute_packet.py"


def _die(msg: str) -> "None":
    print(f"ERROR: {msg}", file=sys.stderr)
    raise SystemExit(2)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    os.umask(0o077)
    if not REAL.is_file() or REAL.is_symlink():
        _die(f"missing/unsafe real builder: {REAL}")
    # find --packet-dir
    out_dir = None
    for i, a in enumerate(argv):
        if a == "--packet-dir" and i + 1 < len(argv):
            out_dir = Path(argv[i + 1])
        elif a.startswith("--packet-dir="):
            out_dir = Path(a.split("=", 1)[1])
    if out_dir is None:
        # passthrough
        return subprocess.run([sys.executable, str(REAL), *argv]).returncode
    if out_dir.exists() and out_dir.is_symlink():
        _die(f"packet-dir must not be a symlink: {out_dir}")
    if out_dir.exists() and not out_dir.is_dir():
        _die(f"packet-dir must be a directory: {out_dir}")

    lock_base = Path(os.environ.get("TMPDIR") or "/data/user/0/ai.antigem/files/usr/tmp/opencode")
    lock_base.mkdir(parents=True, exist_ok=True)
    lock_file = lock_base / "keystone_build_dispute_packet.lock"
    if lock_file.exists() and lock_file.is_symlink():
        _die(f"lock file must not be a symlink: {lock_file}")

    with open(lock_file, "a", encoding="utf-8") as lock_fh:
        try:
            import fcntl
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        except Exception:
            pass
        with tempfile.TemporaryDirectory(prefix="kh_pkt_stage_", dir=str(lock_base)) as td:
            stage = Path(td) / "packet"
            stage.mkdir(parents=True, exist_ok=True)
            staged_argv = []
            i = 0
            while i < len(argv):
                a = argv[i]
                if a == "--packet-dir":
                    staged_argv += [a, str(stage)]
                    i += 2
                    continue
                if a.startswith("--packet-dir="):
                    staged_argv.append(f"--packet-dir={stage}")
                    i += 1
                    continue
                staged_argv.append(a)
                i += 1
            proc = subprocess.run([sys.executable, str(REAL), *staged_argv], capture_output=True, text=True)
            if proc.returncode != 0:
                sys.stdout.write(proc.stdout)
                sys.stderr.write(proc.stderr)
                return proc.returncode
            # promote
            out_dir.mkdir(parents=True, exist_ok=True)
            os.chmod(out_dir, 0o700)
            staged = [p for p in sorted(stage.rglob("*")) if p.is_file() and not p.is_symlink()]
            for src in staged:
                rel = src.relative_to(stage)
                dst = out_dir / rel
                if dst.exists() and dst.is_symlink():
                    _die(f"refusing to overwrite symlink destination: {dst}")
                dst.parent.mkdir(parents=True, exist_ok=True)
                fd, tmp = tempfile.mkstemp(prefix=".tmp_promote_", dir=str(dst.parent))
                os.close(fd)
                try:
                    shutil.copyfile(src, tmp)
                    os.chmod(tmp, 0o600)
                    os.replace(tmp, dst)
                finally:
                    if os.path.exists(tmp):
                        os.unlink(tmp)
            staged_rels = {p.relative_to(stage).as_posix() for p in staged}
            for p in sorted(out_dir.rglob("*")):
                if p.is_dir():
                    continue
                rel = p.relative_to(out_dir).as_posix()
                if rel in staged_rels:
                    continue
                if p.is_symlink() or not p.is_file():
                    _die(f"refusing to remove non-regular stale file: {p}")
                p.unlink()
    # verify builder-generated MANIFEST.sha256 when present
    manifest = out_dir / "MANIFEST.sha256"
    if manifest.is_file() and not manifest.is_symlink():
        for ln in manifest.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            parts = ln.split("  ", 1)
            if len(parts) != 2:
                _die(f"malformed MANIFEST line: {ln!r}")
            digest, rel = parts
            target = out_dir / rel
            if target.is_symlink() or not target.is_file():
                _die(f"manifest target missing/unsafe: {rel}")
            h = hashlib.sha256()
            with open(target, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
            if h.hexdigest() != digest:
                _die(f"sha256 mismatch for {rel}")
    out = proc.stdout.replace(str(stage), str(out_dir))
    err = proc.stderr.replace(str(stage), str(out_dir))
    sys.stdout.write(out)
    sys.stderr.write(err)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
