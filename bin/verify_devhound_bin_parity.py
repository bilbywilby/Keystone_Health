#!/usr/bin/env python3
import hashlib
import os
from pathlib import Path
import sys

BRAND_SCRIPTS = (
    "ez-brand-repo.sh",
    "audit-brand-assets.sh",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    repo_bin = repo_root / "bin"
    home_bin = Path(os.environ.get("HOME", str(Path.home()))) / "bin"
    manifest_path = repo_root / "MANIFEST.sha256"

    failures: list[str] = []

    for name in BRAND_SCRIPTS:
        src = repo_bin / name
        dst = home_bin / name
        if not src.is_file() or src.is_symlink():
            failures.append(f"invalid source file: {src}")
            continue
        if not dst.is_file() or dst.is_symlink():
            failures.append(f"invalid destination file: {dst}")
            continue
        if src.read_bytes() != dst.read_bytes():
            failures.append(f"byte-for-byte mismatch: {src} != {dst}")

    if not manifest_path.is_file() or manifest_path.is_symlink():
        failures.append(f"missing or symlink manifest: {manifest_path}")
    else:
        rel_paths: list[str] = []
        for lineno, raw in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), start=1):
            if not raw.strip() or "  " not in raw:
                failures.append(f"malformed manifest line {lineno}")
                continue
            digest_hex, rel_path = raw.split("  ", 1)
            rel_path = rel_path.strip()
            target = repo_root / rel_path
            if not target.is_file() or target.is_symlink():
                failures.append(f"manifest file missing or symlink ({lineno}): {rel_path}")
                continue
            actual = sha256_file(target)
            if actual != digest_hex.strip().lower():
                failures.append(f"sha256 mismatch for {rel_path}: {actual} != {digest_hex.strip()}")
            rel_paths.append(rel_path)

        if rel_paths != sorted(rel_paths):
            failures.append("MANIFEST.sha256 is not sorted by path")

        for name in BRAND_SCRIPTS:
            expected_rel = f"bin/{name}"
            if expected_rel not in rel_paths:
                failures.append(f"missing {expected_rel} in MANIFEST.sha256")

    if failures:
        for item in failures:
            print(f"FAIL: {item}", file=sys.stderr)
        return 1

    print("OK: bin/ and ~/bin/ match byte-for-byte and MANIFEST.sha256 is valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
