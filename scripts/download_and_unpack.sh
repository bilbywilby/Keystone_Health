#!/usr/bin/env bash
# User-friendly helper: download (optional), verify (optional), and safely unpack
# a Keystone Health release/archive. Works on Termux/Linux/macOS with bash+python3.
set -euo pipefail
umask 077
export LC_ALL=C

usage() {
  cat <<'USAGE'
Usage:
  scripts/download_and_unpack.sh --url <URL> --out <dir> [--sha256 <HEX|path>]
  scripts/download_and_unpack.sh --file <archive.zip> --out <dir> [--sha256 <HEX|path>]

Options:
  --url URL       Download archive from URL (https://...).
  --file PATH     Use an existing local archive (.zip / .tar.gz / .tgz / .tar).
  --out DIR       Directory to unpack into (created if missing).
  --sha256 VALUE  Expected SHA-256 hex, or a path to a .sha256 file.
  --name NAME     Optional filename to save as (default: derived from URL/file).
  --force         Allow unpacking into a non-empty output directory.
  --dry-run       Inspect archive and verify checks/safety; do not extract.
  --list          List archive members (implies --dry-run).
  -h, --help      Show this help.

Examples:
  scripts/download_and_unpack.sh --url "https://github.com/bilbywilby/Keystone_Health/releases/download/vX.Y.Z/keystone.zip" \
    --sha256 keystone.zip.sha256 --out ./keystone-release

  scripts/download_and_unpack.sh --file ./app-debug.apk.zip --out ./unpacked

Notes:
  - Requires: python3. For downloads: curl or wget.
  - Safe unpack: rejects absolute/parent-traversal paths, symlinks, and link entries.
  - Verifies checksum before unpacking when --sha256 is provided.
  - Supports zip and tar archives (tar.gz/tgz/tar.bz2/tar.xz/tar).
USAGE
}

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
info() { printf '==> %s\n' "$*"; }

URL=""
FILE=""
OUT=""
SHA256_ARG=""
NAME=""
FORCE="0"
DRY_RUN="0"
LIST_ONLY="0"

while [ $# -gt 0 ]; do
  case "$1" in
    --url) URL="${2:-}"; shift 2 ;;
    --file) FILE="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --sha256) SHA256_ARG="${2:-}"; shift 2 ;;
    --name) NAME="${2:-}"; shift 2 ;;
    --force) FORCE="1"; shift ;;
    --dry-run) DRY_RUN="1"; shift ;;
    --list) LIST_ONLY="1"; DRY_RUN="1"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown argument: $1 (use --help)" ;;
  esac
done

if [ -n "$URL" ] && [ -n "$FILE" ]; then die "Use either --url or --file, not both"; fi
if [ -z "$URL" ] && [ -z "$FILE" ]; then die "Provide --url or --file (use --help)"; fi
if [ -z "$OUT" ]; then
  if [ "$DRY_RUN" = "1" ]; then
    OUT="$WORK_DIR/dryrun-out"
  else
    usage >&2; die "--out is required (or use --dry-run/--list)"
  fi
fi

command -v python3 >/dev/null 2>&1 || die "python3 is required"

TMPDIR_BASE="${TMPDIR:-/tmp}"
mkdir -p "$TMPDIR_BASE"
WORK_DIR="$(mktemp -d "${TMPDIR_BASE%/}/kh-unpack.XXXXXX")"
cleanup() { rm -rf "$WORK_DIR"; }
trap cleanup EXIT HUP INT TERM

ARCHIVE=""

if [ -n "$URL" ]; then
  case "$URL" in
    https://*|http://*) ;; 
    *) die "URL must start with http:// or https://" ;;
  esac
  if [ -z "$NAME" ]; then
    NAME="$(basename "${URL%%\?*}")"
  fi
  [ -n "$NAME" ] || NAME="downloaded-archive.zip"
  ARCHIVE="$WORK_DIR/$NAME"
  info "Downloading: $URL"
  if command -v curl >/dev/null 2>&1; then
    curl -fL --retry 3 --retry-delay 1 --continue-at - -o "$ARCHIVE.part" "$URL"
  elif command -v wget >/dev/null 2>&1; then
    wget -c -O "$ARCHIVE.part" "$URL"
  else
    die "Need curl or wget to download"
  fi
  mv -f "$ARCHIVE.part" "$ARCHIVE"
  info "Downloaded to temporary file: $(basename "$ARCHIVE")"
else
  [ -f "$FILE" ] || die "File not found: $FILE"
  ARCHIVE="$FILE"
  info "Using local archive: $ARCHIVE"
fi

# Auto-detect local sidecar checksum file when --sha256 not provided.
if [ -z "$SHA256_ARG" ] && [ -n "$FILE" ] && [ -f "${FILE}.sha256" ]; then
  SHA256_ARG="${FILE}.sha256"
  info "Found checksum sidecar: ${FILE}.sha256"
fi

if [ -n "$SHA256_ARG" ]; then
  info "Verifying SHA-256 checksum"
  python3 - "$ARCHIVE" "$SHA256_ARG" <<'PY'
import hashlib, os, re, sys
archive, arg = sys.argv[1], sys.argv[2]
if os.path.isfile(arg):
    text = open(arg, 'r', encoding='utf-8').read().strip()
    # accept "HASH  filename" or just HASH
    m = re.search(r'\b([0-9a-fA-F]{64})\b', text)
    if not m:
        raise SystemExit(f'ERROR: no SHA-256 hash found in {arg}')
    expected = m.group(1).lower()
else:
    arg = arg.strip().lower()
    if not re.fullmatch(r'[0-9a-f]{64}', arg):
        raise SystemExit('ERROR: --sha256 must be a 64-char hex digest or a .sha256 file path')
    expected = arg
h = hashlib.sha256()
with open(archive, 'rb') as f:
    for chunk in iter(lambda: f.read(65536), b''):
        h.update(chunk)
actual = h.hexdigest()
if actual != expected:
    raise SystemExit(f'ERROR: SHA-256 mismatch\n  expected: {expected}\n  actual:   {actual}')
print(f'OK: SHA-256 verified ({actual})')
PY
fi

mkdir -p "$OUT"
OUT_ABS="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$OUT")"

# Refuse to mix into a non-empty directory unless --force is given (not needed for dry-run).
if [ "$DRY_RUN" != "1" ] && [ "$FORCE" != "1" ] && [ -n "$(ls -A "$OUT_ABS" 2>/dev/null)" ]; then
  die "Output directory is not empty: $OUT_ABS (use --force to unpack anyway)"
fi

if [ "$DRY_RUN" = "1" ]; then
  info "Dry-run: inspecting archive (no files will be written)"
else
  info "Unpacking safely to: $OUT_ABS"
fi
python3 - "$ARCHIVE" "$OUT_ABS" "$DRY_RUN" "$LIST_ONLY" <<'PY'
import os, re, stat, sys, tarfile, zipfile

archive, out, dry_run, list_only = sys.argv[1], sys.argv[2], sys.argv[3] == '1', sys.argv[4] == '1'
out_real = os.path.realpath(out)

def safe_target(name: str) -> str:
    if not name or name.endswith('/'):
        return ''
    if name.startswith('/') or name.startswith('\\') or re.match(r'^[A-Za-z]:', name):
        raise SystemExit(f'ERROR: unsafe absolute path in archive: {name!r}')
    norm = os.path.normpath(name)
    if norm == '.' or norm.startswith('..' + os.sep) or norm == '..' or os.path.isabs(norm):
        raise SystemExit(f'ERROR: unsafe path traversal in archive: {name!r}')
    target = os.path.realpath(os.path.join(out_real, norm))
    if not (target == out_real or target.startswith(out_real + os.sep)):
        raise SystemExit(f'ERROR: archive entry escapes output dir: {name!r}')
    return target

def apply_mode(target: str, src_mode: int) -> None:
    os.chmod(target, 0o700 if (src_mode & 0o100) else 0o600)

def extract_zip() -> int:
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        if not infos:
            raise SystemExit('ERROR: archive is empty')
        extracted = 0
        for info in infos:
            name = info.filename
            if list_only:
                print(name)
            if name.endswith('/'):
                dir_target = os.path.realpath(os.path.join(out_real, os.path.normpath(name)))
                if not (dir_target == out_real or dir_target.startswith(out_real + os.sep)):
                    raise SystemExit(f'ERROR: unsafe directory path in archive: {name!r}')
                if not dry_run:
                    os.makedirs(dir_target, mode=0o700, exist_ok=True)
                continue
            target = safe_target(name)
            if not target:
                continue
            mode = (info.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise SystemExit(f'ERROR: symlink entry refused: {name!r}')
            if not dry_run:
                os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
                with z.open(info, 'r') as src, open(target, 'wb') as dst:
                    for chunk in iter(lambda: src.read(65536), b''):
                        dst.write(chunk)
                apply_mode(target, (info.external_attr >> 16) & 0o777)
            extracted += 1
        return extracted

def extract_tar() -> int:
    # Support .tar, .tar.gz, .tgz, .tar.bz2, .tar.xz
    with tarfile.open(archive, mode='r:*') as tf:
        members = tf.getmembers()
        if not members:
            raise SystemExit('ERROR: archive is empty')
        extracted = 0
        for m in members:
            name = m.name
            if list_only:
                print(name)
            if m.isdir():
                dir_target = os.path.realpath(os.path.join(out_real, os.path.normpath(name)))
                if not (dir_target == out_real or dir_target.startswith(out_real + os.sep)):
                    raise SystemExit(f'ERROR: unsafe directory path in archive: {name!r}')
                if not dry_run:
                    os.makedirs(dir_target, mode=0o700, exist_ok=True)
                continue
            if m.issym() or m.islnk():
                raise SystemExit(f'ERROR: link entry refused: {name!r}')
            if not m.isreg():
                # skip devices/fifos/etc.
                continue
            target = safe_target(name)
            if not target:
                continue
            if not dry_run:
                os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
                src = tf.extractfile(m)
                if src is None:
                    raise SystemExit(f'ERROR: unable to read archive entry: {name!r}')
                with src, open(target, 'wb') as dst:
                    for chunk in iter(lambda: src.read(65536), b''):
                        dst.write(chunk)
                apply_mode(target, m.mode & 0o777)
            extracted += 1
        return extracted

lower = archive.lower()
if lower.endswith('.zip'):
    count = extract_zip()
elif lower.endswith(('.tar.gz', '.tgz', '.tar.bz2', '.tbz2', '.tar.xz', '.txz', '.tar')):
    count = extract_tar()
else:
    # Try zip first, then tar (real-world files sometimes misnamed)
    try:
        count = extract_zip()
    except zipfile.BadZipFile:
        count = extract_tar()
if dry_run:
    print(f'OK: dry-run passed ({count} file(s) inspected, no files written)')
else:
    print(f'OK: extracted {count} file(s)')
PY

info "Done."
if [ "$DRY_RUN" = "1" ]; then
  info "Dry-run complete (no files written). Archive: $ARCHIVE"
else
  info "Unpacked files are in: $OUT_ABS"
fi
