#!/usr/bin/env bash
# Render Steam app_build.vdf and Epic BuildPatchTool args for one release tag.
# Usage: stage_store_configs.sh <tag> <content_root> [steam_preview]
#
# Steam: requires STEAM_APP_ID and STEAM_DEPOT_ID.
# Epic:  rendered only when EPIC_ORG_ID is set; then EPIC_PRODUCT_ID,
#        EPIC_ARTIFACT_ID and EPIC_CLIENT_ID are required. The client secret
#        is referenced as EPIC_CLIENT_SECRET, never written to disk.
set -euo pipefail
umask 077

TAG="${1:?Usage: $0 <tag> <content_root> [steam_preview]}"
CONTENT_ROOT="${2:?Usage: $0 <tag> <content_root> [steam_preview]}"
STEAM_PREVIEW="${3:-1}"

case "${TAG}" in
  .*|*[!A-Za-z0-9._-]*) echo "Invalid tag: ${TAG}" >&2; exit 2 ;;
esac
[ -d "${CONTENT_ROOT}" ] || { echo "Content root not found: ${CONTENT_ROOT}" >&2; exit 1; }
case "${STEAM_PREVIEW}" in
  0|1) ;;
  *) echo "steam_preview must be 0 or 1 (got '${STEAM_PREVIEW}')" >&2; exit 2 ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STAGE_ROOT="${RELEASE_STAGE_ROOT:-${TMPDIR:-/tmp}/release_pipeline}"
STORE_DIR="${STAGE_ROOT}/${TAG}/store_stage"
mkdir -p "${STORE_DIR}"
chmod 0700 "${STAGE_ROOT}" "${STAGE_ROOT}/${TAG}" "${STORE_DIR}"

STEAM_PREVIEW="${STEAM_PREVIEW}" RELEASE_STAGE_ROOT="${STAGE_ROOT}" \
  bash "${SCRIPT_DIR}/render_steam_vdf.sh" "${TAG}" "${CONTENT_ROOT}"

EPIC_ARGS="${STORE_DIR}/epic_bpt_args.txt"
if [ -n "${EPIC_ORG_ID:-}" ]; then
  [ -n "${EPIC_PRODUCT_ID:-}" ] || { echo "EPIC_PRODUCT_ID is required" >&2; exit 1; }
  [ -n "${EPIC_ARTIFACT_ID:-}" ] || { echo "EPIC_ARTIFACT_ID is required" >&2; exit 1; }
  [ -n "${EPIC_CLIENT_ID:-}" ] || { echo "EPIC_CLIENT_ID is required" >&2; exit 1; }

  CLOUD_DIR="${EPIC_CLOUD_DIR:-${STORE_DIR}/epic_cloud}"
  mkdir -p "${CLOUD_DIR}"
  chmod 0700 "${CLOUD_DIR}"

  tmp_args="$(mktemp "${EPIC_ARGS}.tmp.XXXXXX")"
  {
    printf '%s\n' "-mode=PatchGeneration"
    printf -- '-OrganizationId=%s\n' "${EPIC_ORG_ID}"
    printf -- '-ProductId=%s\n' "${EPIC_PRODUCT_ID}"
    printf -- '-ArtifactId=%s\n' "${EPIC_ARTIFACT_ID}"
    printf -- '-ClientId=%s\n' "${EPIC_CLIENT_ID}"
    printf '%s\n' "-ClientSecretEnvVar=EPIC_CLIENT_SECRET"
    printf -- '-BuildVersion=%s\n' "${TAG}"
    if [ -n "${EPIC_APP_LAUNCH:-}" ]; then
      printf -- '-AppLaunch=%s\n' "${EPIC_APP_LAUNCH}"
    fi
    if [ -n "${EPIC_APP_ARGS:-}" ]; then
      printf -- '-AppArgs=%s\n' "${EPIC_APP_ARGS}"
    fi
    printf -- '-BuildRoot=%s\n' "${CONTENT_ROOT}"
    printf -- '-CloudDir=%s\n' "${CLOUD_DIR}"
  } >"${tmp_args}"
  chmod 0600 "${tmp_args}"
  mv -f "${tmp_args}" "${EPIC_ARGS}"
  echo "Wrote ${EPIC_ARGS}"
else
  echo "EPIC_ORG_ID not set; skipping Epic BuildPatchTool args."
fi
