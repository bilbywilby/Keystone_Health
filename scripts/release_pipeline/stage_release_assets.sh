#!/usr/bin/env bash
# Stage a release artifact, a full Git bundle and a deterministic MANIFEST.sha256.
# Usage: stage_bundle_release.sh <repo_dir> <tag> <artifact_path>
set -euo pipefail
umask 077

REPO_DIR="${1:?Usage: $0 <repo_dir> <tag> <artifact_path>}"
TAG="${2:?Usage: $0 <repo_dir> <tag> <artifact_path>}"
ARTIFACT_PATH="${3:?Usage: $0 <repo_dir> <tag> <artifact_path>}"

case "${TAG}" in
  .*|*[!A-Za-z0-9._-]*) echo "Invalid tag: ${TAG}" >&2; exit 2 ;;
esac
[ -d "${REPO_DIR}/.git" ] || { echo "Not a git repository: ${REPO_DIR}" >&2; exit 1; }
[ -f "${ARTIFACT_PATH}" ] && [ ! -L "${ARTIFACT_PATH}" ] || {
  echo "Artifact missing or is a symlink: ${ARTIFACT_PATH}" >&2; exit 1;
}
if [ -n "$(git -C "${REPO_DIR}" status --porcelain --untracked-files=no)" ]; then
  echo "Working tree is not clean; the bundle would not match the release artifact." >&2
  exit 1
fi

STAGE_ROOT="${RELEASE_STAGE_ROOT:-${TMPDIR:-/tmp}/release_pipeline}"
STAGE_DIR="${STAGE_ROOT}/${TAG}/assets"
if [ -e "${STAGE_DIR}/MANIFEST.sha256" ]; then
  echo "Staging directory already holds a release; move it aside or use a new tag: ${STAGE_DIR}" >&2
  exit 1
fi
mkdir -p "${STAGE_DIR}"
chmod 0700 "${STAGE_ROOT}" "${STAGE_ROOT}/${TAG}" "${STAGE_DIR}"

ARTIFACT_NAME="$(basename "${ARTIFACT_PATH}")"
STAGED_ARTIFACT="${STAGE_DIR}/${ARTIFACT_NAME}"
BUNDLE_NAME="repo-${TAG}.bundle"
BUNDLE_PATH="${STAGE_DIR}/${BUNDLE_NAME}"
MANIFEST_PATH="${STAGE_DIR}/MANIFEST.sha256"

cp -f "${ARTIFACT_PATH}" "${STAGED_ARTIFACT}"
chmod 0600 "${STAGED_ARTIFACT}"

# --all already covers every ref, including tags.
git -C "${REPO_DIR}" bundle create "${BUNDLE_PATH}" --all
chmod 0600 "${BUNDLE_PATH}"
git -C "${REPO_DIR}" bundle verify "${BUNDLE_PATH}"

# Record whether the release tag is actually inside the bundle.
if ! git -C "${REPO_DIR}" bundle list-heads "${BUNDLE_PATH}" |
    grep -q "refs/tags/${TAG}$"; then
  echo "note: refs/tags/${TAG} is not in the bundle; recipients cannot check out the release tag." >&2
fi

# Deterministic, NUL-safe, path-sorted manifest excluding itself.
(
  cd "${STAGE_DIR}"
  find . -maxdepth 1 -type f ! -name 'MANIFEST.sha256' -print0 |
    LC_ALL=C sort -z |
    xargs -0 sha256sum >"${MANIFEST_PATH}"
)
chmod 0600 "${MANIFEST_PATH}"

(cd "${STAGE_DIR}" && sha256sum -c "MANIFEST.sha256")

# Convenience sidecars for single-file downloads; both cover the payload files
# already listed in MANIFEST.sha256 (never the manifest itself).
cp "${MANIFEST_PATH}" "${STAGE_DIR}/SHA256SUMS.txt"
(
  cd "${STAGE_DIR}"
  sha256sum "${ARTIFACT_NAME}" >"${ARTIFACT_NAME}.sha256"
)
chmod 0600 "${STAGE_DIR}/SHA256SUMS.txt" "${STAGE_DIR}/${ARTIFACT_NAME}.sha256"
(
  cd "${STAGE_DIR}"
  sha256sum -c "SHA256SUMS.txt"
  sha256sum -c "${ARTIFACT_NAME}.sha256"
)

ls -la "${STAGE_DIR}"
