#!/usr/bin/env python3
"""Create and verify an offline git bundle restore in an isolated temp directory."""
from __future__ import annotations

import hashlib
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(args: list[str], cwd: pathlib.Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=False)


def main() -> int:
    os.umask(0o77)
    with tempfile.TemporaryDirectory(prefix="keystone-offline-", dir=os.environ.get("TMPDIR") or "/data/user/0/ai.antigem/files/usr/tmp/opencode") as temp:
        temp_dir = pathlib.Path(temp)
        bundle = temp_dir / "keystone-main.bundle"

        made = run(["git", "bundle", "create", str(bundle), "main"], cwd=ROOT)
        if made.returncode != 0:
            print("offline-bundle [FAIL]: bundle create failed", file=sys.stderr)
            print(made.stderr, file=sys.stderr)
            return 1

        verified = run(["git", "bundle", "verify", str(bundle)], cwd=ROOT)
        if verified.returncode != 0:
            print("offline-bundle [FAIL]: bundle verify failed", file=sys.stderr)
            print(verified.stderr, file=sys.stderr)
            return 1

        clone = temp_dir / "restore"
        cloned = run(["git", "clone", "--no-local", "--branch", "main", str(bundle), str(clone)], cwd=temp_dir)
        if cloned.returncode != 0:
            print("offline-bundle [FAIL]: isolated restore failed", file=sys.stderr)
            print(cloned.stderr, file=sys.stderr)
            return 1

        integrity = run([sys.executable, "scripts/reference_integrity_check.py"], cwd=clone)
        if integrity.returncode != 0:
            print(integrity.stdout + integrity.stderr, file=sys.stderr)
            return 1

        manifest_sort = run(["bash", "-c", "LC_ALL=C sort -c -k2 MANIFEST.sha256"], cwd=clone)
        if manifest_sort.returncode != 0:
            print("offline-bundle [FAIL]: MANIFEST.sha256 ordering", file=sys.stderr)
            return 1

        manifest_verify = run([sys.executable, "scripts/verify_manifest.py"], cwd=clone)
        if manifest_verify.returncode != 0:
            print(manifest_verify.stdout + manifest_verify.stderr, file=sys.stderr)
            return 1

        digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
        receipt = temp_dir / "OFFLINE_BUNDLE.sha256"
        receipt.write_text(f"{digest}  keystone-main.bundle\n", encoding="utf-8")
        os.chmod(receipt, 0o600)

        receipt_digest = hashlib.sha256(receipt.read_bytes()).hexdigest()

        print("offline-bundle [PASS]: verified git bundle restore")
        print(f"bundle_sha256={digest}")
        print(f"receipt_sha256={receipt_digest}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
