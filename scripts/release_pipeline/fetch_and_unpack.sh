#!/usr/bin/env bash
# Verify a downloaded release asset set, then unpack the artifact safely.
# Usage: fetch_and_unpack.sh --tag <tag> --artifact <path> --dest <dir> [--targets csv] [--dry-run]
set -euo pipefail
umask 077

TAG=""
ARTIFACT=""
DEST=""
TARGETS=""
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: fetch_and_unpack.sh --tag <tag> --artifact <path> --dest <dir> [options]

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

echo "[fetch_and_unpack] tag=${TAG} artifact=${ARTIFACT_NAME} targets=${TARGETS:-all}"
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

if [ "${DRY_RUN}" -eq 1 ]; then
  echo "[DRY-RUN] checksums verified; would unpack into ${DEST} without executing contents"
  case "${ARTIFACT_NAME}" in
    *.apk|*.zip) echo "[DRY-RUN] unzip -t, then unzip -q" ;;
    *.bundle) echo "[DRY-RUN] git init --bare, then git bundle verify" ;;
    *.tar.zst) echo "[DRY-RUN] tar --zstd -tf, then extract" ;;
    *) echo "[DRY-RUN] copy as a plain file" ;;
  esac
  exit 0
fi

case "${ARTIFACT_NAME}" in
  *.apk|*.zip)
    unzip -t "${ARTIFACT}" >/dev/null
    unzip -q "${ARTIFACT}" -d "${DEST}"
    chmod -R u+rwX,go-rwx "${DEST}"
    ;;
  *.bundle)
    git init -q --bare "${DEST}/bundle_check.git"
    git -C "${DEST}/bundle_check.git" bundle verify "${ARTIFACT}"
    ;;
  *.tar.zst)
    tar --zstd -tf "${ARTIFACT}" >/dev/null
    tar --zstd -xf "${ARTIFACT}" -C "${DEST}"
    chmod -R u+rwX,go-rwx "${DEST}"
    ;;
  *)
    cp -p "${ARTIFACT}" "${DEST}/"
    chmod 0600 "${DEST}/${ARTIFACT_NAME}"
    ;;
esac

echo "[fetch_and_unpack] verified and unpacked into ${DEST}"
