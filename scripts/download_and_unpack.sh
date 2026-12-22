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
  --file PATH     Use an existing local archive (.zip).
  --out DIR       Directory to unpack into (created if missing).
  --sha256 VALUE  Expected SHA-256 hex, or a path to a .sha256 file.
  --name NAME     Optional filename to save as (default: derived from URL/file).
  -h, --help      Show this help.

Examples:
  scripts/download_and_unpack.sh --url "https://github.com/bilbywilby/Keystone_Health/releases/download/vX.Y.Z/keystone.zip" \
    --sha256 keystone.zip.sha256 --out ./keystone-release

  scripts/download_and_unpack.sh --file ./app-debug.apk.zip --out ./unpacked

Notes:
  - Requires: python3. For downloads: curl or wget.
  - Unpacking is zip-slip safe (rejects absolute/parent-traversal paths and symlinks).
  - Verifies checksum before unpacking when --sha256 is provided.
USAGE
}

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
info() { printf '==> %s\n' "$*"; }

URL=""
FILE=""
OUT=""
SHA256_ARG=""
NAME=""

while [ $# -gt 0 ]; do
  case "$1" in
    --url) URL="${2:-}"; shift 2 ;;
    --file) FILE="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --sha256) SHA256_ARG="${2:-}"; shift 2 ;;
    --name) NAME="${2:-}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown argument: $1 (use --help)" ;;
  esac
done

[ -n "$OUT" ] || { usage >&2; die "--out is required"; }
if [ -n "$URL" ] && [ -n "$FILE" ]; then die "Use either --url or --file, not both"; fi
if [ -z "$URL" ] && [ -z "$FILE" ]; then die "Provide --url or --file (use --help)"; fi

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
    curl -fL --retry 3 --retry-delay 1 -o "$ARCHIVE.part" "$URL"
  elif command -v wget >/dev/null 2>&1; then
    wget -O "$ARCHIVE.part" "$URL"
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

info "Unpacking safely to: $OUT_ABS"
python3 - "$ARCHIVE" "$OUT_ABS" <<'PY'
import os, re, stat, sys, zipfile

archive, out = sys.argv[1], sys.argv[2]
out_real = os.path.realpath(out)

def safe_target(name: str) -> str:
    # normalize zip path (zip uses /)
    if not name or name.endswith('/'):
        return ''
    # reject absolute paths and drive letters
    if name.startswith('/') or name.startswith('\\') or re.match(r'^[A-Za-z]:', name):
        raise SystemExit(f'ERROR: unsafe absolute path in archive: {name!r}')
    norm = os.path.normpath(name)
    if norm == '.' or norm.startswith('..' + os.sep) or norm == '..' or os.path.isabs(norm):
        raise SystemExit(f'ERROR: unsafe path traversal in archive: {name!r}')
    target = os.path.realpath(os.path.join(out_real, norm))
    if not (target == out_real or target.startswith(out_real + os.sep)):
        raise SystemExit(f'ERROR: archive entry escapes output dir: {name!r}')
    return target

with zipfile.ZipFile(archive) as z:
    infos = z.infolist()
    if not infos:
        raise SystemExit('ERROR: archive is empty')
    extracted = 0
    for info in infos:
        name = info.filename
        # skip directory entries
        if name.endswith('/'):
            dir_target = os.path.realpath(os.path.join(out_real, os.path.normpath(name)))
            if not (dir_target == out_real or dir_target.startswith(out_real + os.sep)):
                raise SystemExit(f'ERROR: unsafe directory path in archive: {name!r}')
            os.makedirs(dir_target, mode=0o700, exist_ok=True)
            continue
        target = safe_target(name)
        if not target:
            continue
        # reject symlinks (unix external_attr high bits)
        mode = (info.external_attr >> 16) & 0o170000
        if mode == stat.S_IFLNK:
            raise SystemExit(f'ERROR: symlink entry refused: {name!r}')
        os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
        with z.open(info, 'r') as src, open(target, 'wb') as dst:
            while True:
                chunk = src.read(65536)
                if not chunk:
                    break
                dst.write(chunk)
        # apply safe permissions (no exec by default; preserve exec bit if present)
        src_mode = (info.external_attr >> 16) & 0o777
        if src_mode & 0o100:
            os.chmod(target, 0o700)
        else:
            os.chmod(target, 0o600)
        extracted += 1
    print(f'OK: extracted {extracted} file(s)')
PY

info "Done."
info "Unpacked files are in: $OUT_ABS"
