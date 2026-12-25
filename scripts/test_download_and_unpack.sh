#!/usr/bin/env bash
# Self-test for scripts/download_and_unpack.sh (no network).
set -euo pipefail
umask 077
export LC_ALL=C

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
SCRIPT="$ROOT/scripts/download_and_unpack.sh"
TMPBASE="${TMPDIR:-/tmp}"
mkdir -p "$TMPBASE"
TMP="$(mktemp -d "$TMPBASE/kh-dltest.XXXXXX")"
cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT HUP INT TERM

pass() { printf 'PASS: %s\n' "$1"; }
fail() { printf 'FAIL: %s\n' "$1" >&2; exit 1; }

[ -x "$SCRIPT" ] || fail "missing executable $SCRIPT"

# 1) zip + checksum
mkdir -p "$TMP/src/sub"
printf 'hello\n' > "$TMP/src/a.txt"
printf 'world\n' > "$TMP/src/sub/b.txt"
python3 - <<'PY' "$TMP/src" "$TMP/ok.zip"
import os, sys, zipfile
base, zpath = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(zpath, 'w') as z:
    z.write(os.path.join(base,'a.txt'), 'a.txt')
    z.write(os.path.join(base,'sub/b.txt'), 'sub/b.txt')
PY
HASH=$(python3 - <<'PY' "$TMP/ok.zip"
import hashlib,sys
h=hashlib.sha256()
h.update(open(sys.argv[1],'rb').read())
print(h.hexdigest())
PY
)
bash "$SCRIPT" --file "$TMP/ok.zip" --sha256 "$HASH" --out "$TMP/out-zip" >/dev/null
[ "$(cat "$TMP/out-zip/sub/b.txt")" = "world" ] || fail "zip content mismatch"
pass "zip extract + sha256"

# 2) tar.gz
python3 - <<'PY' "$TMP/src" "$TMP/ok.tar.gz"
import os, sys, tarfile
base, zpath = sys.argv[1], sys.argv[2]
with tarfile.open(zpath, 'w:gz') as tf:
    tf.add(os.path.join(base,'a.txt'), arcname='a.txt')
    tf.add(os.path.join(base,'sub/b.txt'), arcname='sub/b.txt')
PY
bash "$SCRIPT" --file "$TMP/ok.tar.gz" --out "$TMP/out-tar" >/dev/null
[ "$(cat "$TMP/out-tar/a.txt")" = "hello" ] || fail "tar content mismatch"
pass "tar.gz extract"

# 3) checksum mismatch
if bash "$SCRIPT" --file "$TMP/ok.zip" --sha256 "0000" --out "$TMP/out-bad" >/dev/null 2>&1; then
  fail "checksum mismatch should fail"
fi
pass "checksum mismatch rejected"

# 4) zip-slip
python3 - <<'PY' "$TMP/bad.zip"
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], 'w') as z:
    z.writestr('../evil.txt', 'oops')
PY
if bash "$SCRIPT" --file "$TMP/bad.zip" --out "$TMP/out-slip" >/dev/null 2>&1; then
  fail "zip-slip should fail"
fi
pass "zip-slip rejected"

# 5) tar symlink rejected
python3 - <<'PY' "$TMP/bad.tar"
import sys, tarfile, io
with tarfile.open(sys.argv[1], 'w') as tf:
    info = tarfile.TarInfo('link')
    info.type = tarfile.SYMTYPE
    info.linkname = '/etc/passwd'
    tf.addfile(info)
PY
if bash "$SCRIPT" --file "$TMP/bad.tar" --out "$TMP/out-link" >/dev/null 2>&1; then
  fail "symlink should fail"
fi
pass "symlink rejected"

# 6) non-empty output dir refused without --force, allowed with --force
mkdir -p "$TMP/out-exists"
printf 'x' > "$TMP/out-exists/existing.txt"
if bash "$SCRIPT" --file "$TMP/ok.zip" --out "$TMP/out-exists" >/dev/null 2>&1; then
  fail "non-empty out dir should fail without --force"
fi
bash "$SCRIPT" --file "$TMP/ok.zip" --out "$TMP/out-exists" --force >/dev/null
[ "$(cat "$TMP/out-exists/a.txt")" = "hello" ] || fail "force extract failed"
pass "non-empty dir guard + --force"

# 7) auto-detect .sha256 sidecar
printf '%s  %s\n' "$HASH" "$(basename "$TMP/ok.zip")" > "$TMP/ok.zip.sha256"
bash "$SCRIPT" --file "$TMP/ok.zip" --out "$TMP/out-sidecar" >/dev/null
[ "$(cat "$TMP/out-sidecar/a.txt")" = "hello" ] || fail "sidecar extract failed"
pass "sha256 sidecar auto-detect"

printf 'OK: download_and_unpack self-test passed\n'
