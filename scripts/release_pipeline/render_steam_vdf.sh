#!/usr/bin/env bash
# Render a tag-scoped SteamPipe app_build.vdf for the modular release pipeline.
# Usage: render_steam_vdf.sh <tag> <content_root>
set -euo pipefail
umask 077

TAG="${1:?Usage: $0 <tag> <content_root>}"
CONTENT_ROOT="${2:?Usage: $0 <tag> <content_root>}"

case "${TAG}" in
  .*|*[!A-Za-z0-9._-]*) echo "Invalid tag: ${TAG}" >&2; exit 2 ;;
esac
[ -d "${CONTENT_ROOT}" ] || { echo "Content root not found: ${CONTENT_ROOT}" >&2; exit 1; }
CONTENT_ROOT="$(cd "${CONTENT_ROOT}" && pwd)"

APP_ID="${STEAM_APP_ID:?Set STEAM_APP_ID}"
DEPOT_ID="${STEAM_DEPOT_ID:?Set STEAM_DEPOT_ID}"
case "${APP_ID}${DEPOT_ID}" in
  *[!0-9]*) echo "Steam AppID/DepotID must be numeric" >&2; exit 2 ;;
esac

STAGE_ROOT="${RELEASE_STAGE_ROOT:-${TMPDIR:-/tmp}/release_pipeline}"
STAGE_DIR="${STAGE_ROOT}/${TAG}"
STEAM_OUT="${STAGE_DIR}/steam_output"
mkdir -p "${STEAM_OUT}"
chmod 0700 "${STAGE_DIR}" "${STEAM_OUT}"

vdf_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'
}

VDF="${STAGE_DIR}/app_build.vdf"
tmp_vdf="$(mktemp "${VDF}.tmp.XXXXXX")"
{
  printf '"AppBuild"\n{\n'
  printf '\t"AppID" "%s"\n' "${APP_ID}"
  printf '\t"Desc" "Release %s"\n' "$(vdf_escape "${TAG}")"
  printf '\t"ContentRoot" "%s"\n' "$(vdf_escape "${CONTENT_ROOT}")"
  printf '\t"BuildOutput" "%s"\n' "$(vdf_escape "${STEAM_OUT}")"
  printf '\t"Preview" "%s"\n' "${STEAM_PREVIEW:-0}"
  if [ -n "${STEAM_SET_LIVE:-}" ]; then
    printf '\t"SetLive" "%s"\n' "$(vdf_escape "${STEAM_SET_LIVE}")"
  fi
  printf '\t"Depots"\n\t{\n'
  printf '\t\t"%s"\n\t\t{\n' "${DEPOT_ID}"
  printf '\t\t\t"FileMapping"\n\t\t\t{\n'
  printf '\t\t\t\t"LocalPath" "*"\n'
  printf '\t\t\t\t"DepotPath" "."\n'
  printf '\t\t\t\t"Recursive" "1"\n'
  printf '\t\t\t}\n'
  printf '\t\t}\n\t}\n}\n'
} >"${tmp_vdf}"
chmod 0600 "${tmp_vdf}"
mv -f "${tmp_vdf}" "${VDF}"

echo "Wrote ${VDF}"
