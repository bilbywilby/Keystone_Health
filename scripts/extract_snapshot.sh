#!/usr/bin/env sh
# Safe extractor/verifier for .tar.zst and git bundle snapshots using Python stdlib.
set -eu
umask 077

usage() {
  cat >&2 << 'EOF'
Usage:
  extract_snapshot.sh --archive <path.tar.zst> --sha256 <path.sha256> --dest <dir> [--expected-name <name>]
  extract_snapshot.sh --bundle <path.bundle>  --sha256 <path.sha256> --dest <dir> [--expected-name <name>]
EOF
  exit 2
}

ARCHIVE=""
BUNDLE=""
SIDECAR=""
DEST=""
EXPECTED_NAME=""

while [ "$#" -gt 0 ]; do
  case "$1" in
    --archive)
      [ "$#" -ge 2 ] || usage
      ARCHIVE="$2"
      shift 2
      ;;
    --bundle)
      [ "$#" -ge 2 ] || usage
      BUNDLE="$2"
      shift 2
      ;;
    --sha256)
      [ "$#" -ge 2 ] || usage
      SIDECAR="$2"
      shift 2
      ;;
    --dest)
      [ "$#" -ge 2 ] || usage
      DEST="$2"
      shift 2
      ;;
    --expected-name)
      [ "$#" -ge 2 ] || usage
      EXPECTED_NAME="$2"
      shift 2
      ;;
    *)
      usage
      ;;
  esac
done

[ -n "$SIDECAR" ] && [ -n "$DEST" ] || usage
if [ -n "$ARCHIVE" ] && [ -n "$BUNDLE" ]; then
  echo "ERROR: specify either --archive or --bundle, not both" >&2
  exit 2
fi
if [ -z "$ARCHIVE" ] && [ -z "$BUNDLE" ]; then
  usage
fi

TARGET="${ARCHIVE:-$BUNDLE}"

python3 - "$TARGET" "$SIDECAR" "$DEST" "$EXPECTED_NAME" << 'PYEOF'
import hashlib
import hmac
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

target_arg, sidecar_arg, dest_arg, expected_name = sys.argv[1:5]
HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def refuse_if_symlink_components(path: Path) -> None:
    cur = Path("/") if path.is_absolute() else Path(".")
    for part in path.parts:
        if part in ("", "/"):
            continue
        cur = cur / part
        if cur.exists() or cur.is_symlink():
            st = cur.lstat()
            if stat.S_ISLNK(st.st_mode):
                raise RuntimeError(f"Symlink refused in path: {cur}")


def open_regular_nofollow(path: Path) -> bytes:
    refuse_if_symlink_components(path.parent)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise RuntimeError(f"Not a regular file: {path}")
        chunks = []
        while True:
            buf = os.read(fd, 65536)
            if not buf:
                break
            chunks.append(buf)
        return b"".join(chunks)
    finally:
        os.close(fd)


def parse_sidecar(sidecar_path: Path, target_path: Path, expected_name: str) -> str:
    raw = open_regular_nofollow(sidecar_path).decode("utf-8", errors="strict")
    lines = [ln.rstrip("\r\n") for ln in raw.splitlines() if ln.strip()]
    if len(lines) != 1:
        raise RuntimeError(f"Sidecar must contain exactly 1 entry, got {len(lines)}")

    line = lines[0]
    # Standard sha256sum formats: "<hex>  <name>" or "<hex> *<name>"
    if "  " in line:
        digest, name = line.split("  ", 1)
    elif " *" in line:
        digest, name = line.split(" *", 1)
    else:
        raise RuntimeError("Malformed .sha256 sidecar line")

    if not HEX_RE.match(digest):
        raise RuntimeError("Invalid SHA-256 digest in sidecar")

    basename = Path(name).name
    if name != basename or name in ("", ".", ".."):
        raise RuntimeError(f"Unsafe filename in sidecar: {name!r}")

    if expected_name and name != expected_name:
        raise RuntimeError(f"Sidecar name {name!r} != expected {expected_name!r}")

    if name != target_path.name:
        raise RuntimeError(f"Sidecar name {name!r} != target {target_path.name!r}")

    return digest.lower()


def verify_sha256(target_path: Path, expected_hex: str) -> None:
    data = open_regular_nofollow(target_path)
    actual_hex = hashlib.sha256(data).hexdigest().lower()
    if not hmac.compare_digest(actual_hex, expected_hex):
        raise RuntimeError(f"SHA-256 mismatch for {target_path}")


def is_safe_member_path(member_name: str, dest_root: Path) -> Path:
    if not member_name or member_name.startswith("/"):
        raise RuntimeError(f"Absolute archive path refused: {member_name!r}")
    p = Path(member_name)
    if any(part == ".." for part in p.parts):
        raise RuntimeError(f"Parent traversal refused: {member_name!r}")
    resolved_root = dest_root.resolve()
    candidate = (resolved_root / p).resolve()
    if candidate != resolved_root and resolved_root not in candidate.parents:
        raise RuntimeError(f"Path escape refused: {member_name!r}")
    return candidate


def safe_unpack_tar_zst(archive_path: Path, dest_dir: Path) -> None:
    if shutil.which("zstd") is None:
        raise RuntimeError("zstd binary not found; cannot decompress .tar.zst")

    dest_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    refuse_if_symlink_components(dest_dir)

    with tempfile.TemporaryDirectory(prefix=".zst_unpack_", dir=str(dest_dir.parent)) as tmp:
        tmp_path = Path(tmp)
        tar_path = tmp_path / "payload.tar"
        with tar_path.open("wb") as out_fh:
            proc = subprocess.run(
                ["zstd", "-d", "--stdout", "--no-progress", str(archive_path)],
                stdout=out_fh,
                stderr=subprocess.PIPE,
                check=False,
            )
            if proc.returncode != 0:
                msg = proc.stderr.decode("utf-8", errors="replace").strip()
                raise RuntimeError(f"zstd decompression failed: {msg}")

        with tarfile.open(tar_path, mode="r:") as tf:
            for member in tf.getmembers():
                target_file = is_safe_member_path(member.name, dest_dir)
                if member.issym() or member.islnk():
                    raise RuntimeError(f"Archive link refused: {member.name!r}")
                if member.isdir():
                    target_file.mkdir(mode=0o700, parents=True, exist_ok=True)
                elif member.isfile():
                    target_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    refuse_if_symlink_components(target_file.parent)
                    src = tf.extractfile(member)
                    if src is None:
                        raise RuntimeError(f"Unreadable tar member: {member.name!r}")
                    with src:
                        payload = src.read()
                    fd = os.open(
                        target_file,
                        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                        0o600,
                    )
                    try:
                        os.write(fd, payload)
                    finally:
                        os.close(fd)
                else:
                    raise RuntimeError(f"Unsupported tar member type: {member.name!r}")


def safe_clone_bundle(bundle_path: Path, dest_dir: Path) -> None:
    if shutil.which("git") is None:
        raise RuntimeError("git binary not found")
    if dest_dir.exists() and any(dest_dir.iterdir()):
        raise RuntimeError(f"Destination directory is not empty: {dest_dir}")

    dest_dir.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    refuse_if_symlink_components(dest_dir.parent)

    verify = subprocess.run(
        ["git", "bundle", "verify", str(bundle_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if verify.returncode != 0:
        raise RuntimeError(f"git bundle verify failed: {verify.stderr.strip()}")

    clone = subprocess.run(
        ["git", "clone", "--no-hardlinks", str(bundle_path), str(dest_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    if clone.returncode != 0:
        raise RuntimeError(f"git bundle clone failed: {clone.stderr.strip()}")


def main() -> int:
    target_path = Path(target_arg)
    sidecar_path = Path(sidecar_arg)
    dest_dir = Path(dest_arg)

    expected_hex = parse_sidecar(sidecar_path, target_path, expected_name)
    verify_sha256(target_path, expected_hex)

    if target_path.name.endswith(".tar.zst"):
        safe_unpack_tar_zst(target_path, dest_dir)
    elif target_path.name.endswith(".bundle"):
        safe_clone_bundle(target_path, dest_dir)
    else:
        raise RuntimeError(f"Unsupported snapshot suffix: {target_path.name}")

    print(f"OK: verified {target_path.name} -> {dest_dir}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
PYEOF
