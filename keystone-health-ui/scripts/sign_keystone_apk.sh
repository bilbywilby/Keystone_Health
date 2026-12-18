#!/usr/bin/env bash
# Align, sign and verify a Keystone release APK, writing the result atomically.
set -euo pipefail
umask 077

IN_APK=""
OUT_APK=""
KEYSTORE_PATH=""
KS_ALIAS=""
KS_PASS_ENV="KH_KS_STORE_PASS"
KEY_PASS_ENV="KH_KS_KEY_PASS"
KEY_PASS_OPTIONAL="false"

usage() {
  cat <<'EOF'
Usage: sign_keystone_apk.sh --in-apk <unsigned.apk> --out-apk <signed.apk> --ks <keystore> --alias <alias> [options]

Options:
  --in-apk <path>          Input unsigned release APK
  --out-apk <path>         Destination path for aligned and signed APK
  --ks <path>              Release keystore path (kept outside repo, chmod 0600)
  --alias <name>           Key alias inside the keystore
  --ks-pass-env <var>      Env var holding keystore password (default: KH_KS_STORE_PASS)
  --key-pass-env <var>     Env var holding key password (default: KH_KS_KEY_PASS)
  --allow-empty-key-pass   Allow key password to be omitted if same as store password
  -h, --help               Show this help text
EOF
}

die() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "Required command not found: $1"
}

reject_symlink() {
  local target="$1"
  [ ! -L "$target" ] || die "Refusing symlink: $target"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --in-apk)
      [ "$#" -ge 2 ] || die "Missing value for --in-apk"
      IN_APK="$2"
      shift 2
      ;;
    --out-apk)
      [ "$#" -ge 2 ] || die "Missing value for --out-apk"
      OUT_APK="$2"
      shift 2
      ;;
    --ks)
      [ "$#" -ge 2 ] || die "Missing value for --ks"
      KEYSTORE_PATH="$2"
      shift 2
      ;;
    --alias)
      [ "$#" -ge 2 ] || die "Missing value for --alias"
      KS_ALIAS="$2"
      shift 2
      ;;
    --ks-pass-env)
      [ "$#" -ge 2 ] || die "Missing value for --ks-pass-env"
      KS_PASS_ENV="$2"
      shift 2
      ;;
    --key-pass-env)
      [ "$#" -ge 2 ] || die "Missing value for --key-pass-env"
      KEY_PASS_ENV="$2"
      shift 2
      ;;
    --allow-empty-key-pass)
      KEY_PASS_OPTIONAL="true"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "Unknown option: $1"
      ;;
  esac
done

[ -n "$IN_APK" ] || die "--in-apk is required"
[ -n "$OUT_APK" ] || die "--out-apk is required"
[ -n "$KEYSTORE_PATH" ] || die "--ks is required"
[ -n "$KS_ALIAS" ] || die "--alias is required"

require_cmd zipalign
require_cmd apksigner
require_cmd sha256sum
require_cmd python3

case "$KS_PASS_ENV" in
  [A-Za-z_][A-Za-z0-9_]*) ;;
  *) die "Invalid --ks-pass-env variable name: $KS_PASS_ENV" ;;
esac

case "$KEY_PASS_ENV" in
  [A-Za-z_][A-Za-z0-9_]*) ;;
  *) die "Invalid --key-pass-env variable name: $KEY_PASS_ENV" ;;
esac

KS_PASS_VAL="${!KS_PASS_ENV:-}"
KEY_PASS_VAL="${!KEY_PASS_ENV:-}"

[ -n "$KS_PASS_VAL" ] || die "Environment variable ${KS_PASS_ENV} is empty or unset"
if [ -z "$KEY_PASS_VAL" ] && [ "$KEY_PASS_OPTIONAL" != "true" ]; then
  die "Environment variable ${KEY_PASS_ENV} is empty or unset (pass --allow-empty-key-pass if intentional)"
fi

reject_symlink "$IN_APK"
[ -f "$IN_APK" ] || die "Input APK not found: $IN_APK"

reject_symlink "$KEYSTORE_PATH"
[ -f "$KEYSTORE_PATH" ] || die "Keystore not found: $KEYSTORE_PATH"
chmod 0600 "$KEYSTORE_PATH"

OUT_DIR="$(dirname "$OUT_APK")"
reject_symlink "$OUT_DIR"
mkdir -p "$OUT_DIR"
chmod 0700 "$OUT_DIR"
[ ! -L "$OUT_APK" ] || die "Refusing symlink destination: $OUT_APK"

TMP_BASE="${TMPDIR:-/data/user/0/ai.antigem/files/usr/tmp}"
[ -d "$TMP_BASE" ] || die "Temp directory does not exist: $TMP_BASE"
reject_symlink "$TMP_BASE"

STAGE_DIR="$(mktemp -d "${TMP_BASE}/kh_sign.XXXXXX")"
chmod 0700 "$STAGE_DIR"

cleanup() {
  rm -rf "$STAGE_DIR"
}
trap cleanup EXIT INT TERM

ALIGNED_APK="${STAGE_DIR}/aligned.apk"
SIGNED_STAGE_APK="${STAGE_DIR}/signed.apk"
PASS_FILE="${STAGE_DIR}/secrets.env"

# Write secrets to a private 0600 file in STAGE_DIR; wiped on EXIT trap.
python3 - "$PASS_FILE" "$KS_PASS_VAL" "$KEY_PASS_VAL" <<'PY'
import os
import sys
import tempfile

out_path, ks_pass, key_pass = sys.argv[1:4]
parent = os.path.dirname(out_path)
fd, tmp_path = tempfile.mkstemp(prefix=".ks_pass.", dir=parent)
try:
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"KS_STORE_PASS={ks_pass}\n")
        if key_pass:
            fh.write(f"KS_KEY_PASS={key_pass}\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, out_path)
except Exception:
    if os.path.exists(tmp_path):
        os.unlink(tmp_path)
    raise
PY

# Align before signing so APK Signing Block entries remain valid.
zipalign -p -f 4 "$IN_APK" "$ALIGNED_APK"
chmod 0600 "$ALIGNED_APK"
zipalign -c -p 4 "$ALIGNED_APK"

# Read secrets inside a subshell from the 0600 file rather than exposing on CLI args.
(
  set -a
  # shellcheck disable=SC1090
  . "$PASS_FILE"
  set +a

  sign_args=(
    sign
    --ks "$KEYSTORE_PATH"
    --ks-key-alias "$KS_ALIAS"
    --ks-pass "env:KS_STORE_PASS"
    --v1-signing-enabled false
    --v2-signing-enabled true
    --v3-signing-enabled true
    --out "$SIGNED_STAGE_APK"
  )
  if [ -n "${KS_KEY_PASS:-}" ]; then
    sign_args+=(--key-pass "env:KS_KEY_PASS")
  fi
  sign_args+=("$ALIGNED_APK")

  apksigner "${sign_args[@]}"
)
chmod 0600 "$SIGNED_STAGE_APK"

apksigner verify --verbose --print-certs "$SIGNED_STAGE_APK"

# Atomically install into OUT_APK via sibling temp file + fsync + os.replace.
python3 - "$SIGNED_STAGE_APK" "$OUT_APK" <<'PY'
import os
import sys
import tempfile

src_path, dst_path = sys.argv[1:3]
dst_dir = os.path.dirname(os.path.abspath(dst_path))
fd, tmp_path = tempfile.mkstemp(prefix=".apk_out.", dir=dst_dir)
try:
    with open(src_path, "rb") as rfh, os.fdopen(fd, "wb") as wfh:
        while True:
            chunk = rfh.read(65536)
            if not chunk:
                break
            wfh.write(chunk)
        wfh.flush()
        os.fsync(wfh.fileno())
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, dst_path)
except Exception:
    if os.path.exists(tmp_path):
        os.unlink(tmp_path)
    raise
PY

LC_ALL=C sha256sum "$OUT_APK"
