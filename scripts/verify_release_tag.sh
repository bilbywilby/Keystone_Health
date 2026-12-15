#!/usr/bin/env bash
# Verify a v* release tag against the app version at its commit.
#
# Rules:
#   tag == "v" + versionName at the tagged commit
#   versionCode is strictly greater than every other v* tag's versionCode
#
# Usage: verify_release_tag.sh <repo_dir> <tag>
# Exit: 0 ok/skipped, 1 invariant violation, 2 usage or data error
set -euo pipefail
umask 077

REPO_DIR="${1:?usage: $0 <repo_dir> <tag>}"
TAG="${2:?usage: $0 <repo_dir> <tag>}"
GRADLE_REL="android/app/build.gradle.kts"

case "${TAG}" in
  v[0-9]*) ;;
  *) echo "skip: not a release tag: ${TAG}"; exit 0 ;;
esac

if [ ! -d "${REPO_DIR}/.git" ]; then
  echo "error: not a git repository: ${REPO_DIR}" >&2
  exit 2
fi

if ! git -C "${REPO_DIR}" rev-parse -q --verify "refs/tags/${TAG}" >/dev/null; then
  echo "error: tag not found locally: ${TAG}" >&2
  exit 2
fi

COMMIT="$(git -C "${REPO_DIR}" rev-parse "refs/tags/${TAG}^{commit}")"
if ! GRADLE_CONTENT="$(git -C "${REPO_DIR}" show "${COMMIT}:${GRADLE_REL}" 2>/dev/null)"; then
  echo "error: ${GRADLE_REL} missing at ${COMMIT}" >&2
  exit 2
fi

VERSION_NAME="$(
  printf '%s\n' "${GRADLE_CONTENT}" |
    sed -nE 's/^[[:space:]]*versionName[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' |
    head -n 1
)"
VERSION_CODE="$(
  printf '%s\n' "${GRADLE_CONTENT}" |
    sed -nE 's/^[[:space:]]*versionCode[[:space:]]*=[[:space:]]*([0-9]+).*/\1/p' |
    head -n 1
)"
if [ -z "${VERSION_NAME}" ] || [ -z "${VERSION_CODE}" ]; then
  echo "error: could not parse versionName/versionCode at ${COMMIT}" >&2
  exit 2
fi

EXPECTED_TAG="v${VERSION_NAME}"
if [ "${TAG}" != "${EXPECTED_TAG}" ]; then
  echo "error: tag ${TAG} does not match versionName ${VERSION_NAME} (expected ${EXPECTED_TAG})" >&2
  exit 1
fi

MAX_CODE=0
MAX_TAG=""
while IFS= read -r other; do
  [ -n "${other}" ] || continue
  [ "${other}" = "${TAG}" ] && continue
  other_commit="$(git -C "${REPO_DIR}" rev-parse "refs/tags/${other}^{commit}" 2>/dev/null)" || continue
  other_content="$(git -C "${REPO_DIR}" show "${other_commit}:${GRADLE_REL}" 2>/dev/null)" || continue
  other_code="$(
    printf '%s\n' "${other_content}" |
      sed -nE 's/^[[:space:]]*versionCode[[:space:]]*=[[:space:]]*([0-9]+).*/\1/p' |
      head -n 1
  )"
  [ -n "${other_code}" ] || continue
  if [ "${other_code}" -gt "${MAX_CODE}" ]; then
    MAX_CODE="${other_code}"
    MAX_TAG="${other}"
  fi
done < <(git -C "${REPO_DIR}" tag -l 'v*' --sort=refname)

if [ "${VERSION_CODE}" -le "${MAX_CODE}" ]; then
  echo "error: versionCode ${VERSION_CODE} for ${TAG} is not greater than ${MAX_CODE} (${MAX_TAG})" >&2
  exit 1
fi

echo "OK: ${TAG} -> versionName=${VERSION_NAME} versionCode=${VERSION_CODE} (max other=${MAX_CODE})"
