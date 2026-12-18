#!/usr/bin/env bash
# Publish a Keystone Health GitHub release: verify manifest, validate the APK,
# stage SHA256SUMS.txt atomically, then create/upload/edit/view separately.
set -euo pipefail
umask 077

REPO_SLUG="bilbywilby/keystone-health-ui"
WORK_DIR="${PWD}"
TAG=""
TARGET_COMMIT=""
APK_PATH=""
NOTES_FILE=""
PRERELEASE="false"
CLOBBER="false"

usage() {
  cat <<'EOF'
Usage: publish_keystone_release.sh --tag <vX.Y.Z> --apk <path/to/signed.apk> [options]

Options:
  --repo <owner/repo>     Target repository (default: bilbywilby/keystone-health-ui)
  --dir <path>            Repository root (default: current directory)
  --tag <tag>             Release tag (e.g., v1.0.0)
  --commit <sha>          Expected HEAD commit SHA before publishing (optional)
  --apk <path>            Path to signed APK artifact
  --notes-file <path>     Path to markdown release notes file (optional)
  --prerelease            Mark release as prerelease (default: false)
  --clobber               Pass --clobber to gh release upload
  -h, --help              Show this help text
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
    --repo)
      [ "$#" -ge 2 ] || die "Missing value for --repo"
      REPO_SLUG="$2"
      shift 2
      ;;
    --dir)
      [ "$#" -ge 2 ] || die "Missing value for --dir"
      WORK_DIR="$2"
      shift 2
      ;;
    --tag)
      [ "$#" -ge 2 ] || die "Missing value for --tag"
      TAG="$2"
      shift 2
      ;;
    --commit)
      [ "$#" -ge 2 ] || die "Missing value for --commit"
      TARGET_COMMIT="$2"
      shift 2
      ;;
    --apk)
      [ "$#" -ge 2 ] || die "Missing value for --apk"
      APK_PATH="$2"
      shift 2
      ;;
    --notes-file)
      [ "$#" -ge 2 ] || die "Missing value for --notes-file"
      NOTES_FILE="$2"
      shift 2
      ;;
    --prerelease)
      PRERELEASE="true"
      shift
      ;;
    --clobber)
      CLOBBER="true"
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

[ -n "$TAG" ] || die "--tag is required"
[ -n "$APK_PATH" ] || die "--apk is required"

require_cmd git
require_cmd gh
require_cmd sha256sum
require_cmd apksigner
require_cmd python3

TMP_BASE="${TMPDIR:-/data/user/0/ai.antigem/files/usr/tmp}"
[ -d "$TMP_BASE" ] || die "Temp directory does not exist: $TMP_BASE"
reject_symlink "$TMP_BASE"

STAGE_DIR="$(mktemp -d "${TMP_BASE}/kh_release.XXXXXX")"
chmod 0700 "$STAGE_DIR"

cleanup() {
  rm -rf "$STAGE_DIR"
}
trap cleanup EXIT INT TERM

reject_symlink "$WORK_DIR"
[ -d "$WORK_DIR" ] || die "Repository directory not found: $WORK_DIR"
cd "$WORK_DIR"

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || die "Not inside a Git repository: $WORK_DIR"
[ -z "$(git status --porcelain)" ] || die "Working tree is dirty; commit or clean changes first"

HEAD_SHA="$(git rev-parse HEAD)"
if [ -n "$TARGET_COMMIT" ] && [ "$HEAD_SHA" != "$TARGET_COMMIT" ]; then
  die "HEAD ($HEAD_SHA) does not match expected --commit ($TARGET_COMMIT)"
fi

if git rev-parse -q --verify "refs/tags/${TAG}" >/dev/null 2>&1; then
  TAG_SHA="$(git rev-list -n 1 "$TAG")"
  [ "$TAG_SHA" = "$HEAD_SHA" ] || die "Tag ${TAG} points to ${TAG_SHA}, expected ${HEAD_SHA}"
fi

MANIFEST_FILE="${WORK_DIR}/MANIFEST.sha256"
reject_symlink "$MANIFEST_FILE"
[ -f "$MANIFEST_FILE" ] || die "MANIFEST.sha256 not found at $MANIFEST_FILE"
chmod 0600 "$MANIFEST_FILE"

if [ -f "${WORK_DIR}/scripts/repo_verify.py" ]; then
  reject_symlink "${WORK_DIR}/scripts/repo_verify.py"
  python3 "${WORK_DIR}/scripts/repo_verify.py" manifest-check
fi

LC_ALL=C sha256sum -c "$MANIFEST_FILE" --quiet

reject_symlink "$APK_PATH"
[ -f "$APK_PATH" ] || die "APK file not found: $APK_PATH"
APK_NAME="$(basename "$APK_PATH")"

apksigner verify --verbose --print-certs "$APK_PATH"

STAGE_APK="${STAGE_DIR}/${APK_NAME}"
STAGE_SUMS="${STAGE_DIR}/SHA256SUMS.txt"

cp -p "$APK_PATH" "$STAGE_APK"
chmod 0600 "$STAGE_APK"

(
  cd "$STAGE_DIR"
  LC_ALL=C sha256sum "$APK_NAME" > "${STAGE_SUMS}.tmp"
  chmod 0600 "${STAGE_SUMS}.tmp"
  mv -f "${STAGE_SUMS}.tmp" "$STAGE_SUMS"
)
(
  cd "$STAGE_DIR"
  LC_ALL=C sha256sum -c "SHA256SUMS.txt" --quiet
)

gh auth status >/dev/null 2>&1 || die "GitHub CLI is not authenticated"

if ! gh release view "$TAG" --repo "$REPO_SLUG" >/dev/null 2>&1; then
  create_args=(release create "$TAG" --repo "$REPO_SLUG" --target "$HEAD_SHA" --title "$TAG" --notes "Release ${TAG} (commit ${HEAD_SHA})")
  if [ "$PRERELEASE" = "true" ]; then
    create_args+=(--prerelease)
  fi
  gh "${create_args[@]}"
fi

upload_args=(release upload "$TAG" "$STAGE_APK" "$STAGE_SUMS" --repo "$REPO_SLUG")
if [ "$CLOBBER" = "true" ]; then
  upload_args+=(--clobber)
fi
gh "${upload_args[@]}"

if [ -n "$NOTES_FILE" ]; then
  reject_symlink "$NOTES_FILE"
  [ -f "$NOTES_FILE" ] || die "Notes file not found: $NOTES_FILE"
  gh release edit "$TAG" --repo "$REPO_SLUG" --notes-file "$NOTES_FILE"
else
  APK_SHA256="$(awk '{print $1}' "$STAGE_SUMS")"
  BODY_FILE="${STAGE_DIR}/release_body.md"
  python3 - "$TAG" "$HEAD_SHA" "$APK_NAME" "$APK_SHA256" "$BODY_FILE" <<'PY'
import os
import sys
import tempfile

tag, sha, apk_name, apk_sha, out_path = sys.argv[1:6]
content = (
    f"## Keystone Health {tag}\n\n"
    f"- **Commit:** `{sha}`\n"
    f"- **Artifact:** `{apk_name}`\n"
    f"- **SHA-256:** `{apk_sha}`\n"
    f"- **Verification:** `MANIFEST.sha256` and `apksigner verify` passed prior to upload.\n"
)
parent = os.path.dirname(out_path)
fd, tmp_path = tempfile.mkstemp(prefix=".notes.", dir=parent)
try:
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, out_path)
except Exception:
    if os.path.exists(tmp_path):
        os.unlink(tmp_path)
    raise
PY
  gh release edit "$TAG" --repo "$REPO_SLUG" --notes-file "$BODY_FILE"
fi

gh release view "$TAG" --repo "$REPO_SLUG" --json tagName,isPrerelease,assets,url
