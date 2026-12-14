#!/usr/bin/env bash
# Verify a downloaded release asset set, then unpack the artifact by file type.
# Usage: fetch_and_verify.sh --tag <tag> --artifact <path> --dest <dir> [--targets csv] [--dry-run]
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HANDLERS_DIR="${SCRIPT_DIR}/archive_handlers"

TAG=""
ARTIFACT=""
DEST=""
TARGETS=""
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: fetch_and_verify.sh --tag <tag> --artifact <path> --dest <dir> [options]

Options:
  --tag <tag>        Release tag (required)
  --artifact <path>  Downloaded artifact to verify and unpack (required)
  --dest <dir>       Empty destination directory (required)
  --targets <csv>    Target labels this asset set came from (informational)
  --dry-run          Verify checksums, then print the unpack plan only
  -h, --help         Show this help
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --tag) TAG="${2:?--tag needs a value}"; shift 2 ;;
    --artifact) ARTIFACT="${2:?--artifact needs a value}"; shift 2 ;;
    --dest) DEST="${2:?--dest needs a value}"; shift 2 ;;
    --targets) TARGETS="${2:?--targets needs a value}"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "${TAG}" ] || [ -z "${ARTIFACT}" ] || [ -z "${DEST}" ]; then
  usage >&2
  exit 2
fi

case "${TAG}" in
  .*|*[!A-Za-z0-9._-]*) echo "Invalid tag: ${TAG}" >&2; exit 2 ;;
esac

if [ -L "${ARTIFACT}" ] || [ ! -f "${ARTIFACT}" ]; then
  echo "Artifact missing or is a symlink: ${ARTIFACT}" >&2
  exit 1
fi

ARTIFACT_DIR="$(cd "$(dirname "${ARTIFACT}")" && pwd)"
ARTIFACT_NAME="$(basename "${ARTIFACT}")"
MANIFEST="${ARTIFACT_DIR}/MANIFEST.sha256"
if [ ! -f "${MANIFEST}" ]; then
  echo "Missing manifest: ${MANIFEST}" >&2
  exit 1
fi

echo "[fetch_and_verify] tag=${TAG} artifact=${ARTIFACT_NAME} targets=${TARGETS:-all}"
(
  cd "${ARTIFACT_DIR}"
  sha256sum -c "MANIFEST.sha256"
)

if [ -e "${DEST}" ]; then
  if [ -L "${DEST}" ]; then
    echo "Destination is a symlink: ${DEST}" >&2
    exit 1
  fi
else
  mkdir -p "${DEST}"
fi
chmod 0700 "${DEST}"

if [ -n "$(find "${DEST}" -mindepth 1 -maxdepth 1 -print -quit)" ]; then
  echo "Destination is not empty; refusing to mix unpacked assets: ${DEST}" >&2
  exit 1
fi

handler=""
case "${ARTIFACT_NAME}" in
  *.apk|*.zip) handler="apk" ;;
  *.bundle) handler="git_bundle" ;;
  *.tar.zst) handler="tar_zst" ;;
esac

if [ "${DRY_RUN}" -eq 1 ]; then
  echo "[DRY-RUN] checksums verified; would unpack into ${DEST} without executing contents"
  if [ -n "${handler}" ]; then
    echo "[DRY-RUN] handler: archive_handlers/${handler}.sh"
  else
    echo "[DRY-RUN] no archive handler; copy as a plain file"
  fi
  exit 0
fi

if [ -n "${handler}" ]; then
  handler_path="${HANDLERS_DIR}/${handler}.sh"
  if [ -L "${handler_path}" ] || [ ! -f "${handler_path}" ]; then
    echo "Missing archive handler: ${handler_path}" >&2
    exit 1
  fi
  # shellcheck disable=SC1090
  source "${handler_path}"
  "unpack_${handler}" "${ARTIFACT}" "${DEST}"
else
  cp -p "${ARTIFACT}" "${DEST}/"
  chmod 0600 "${DEST}/${ARTIFACT_NAME}"
fi

echo "[fetch_and_verify] verified and unpacked into ${DEST}"
