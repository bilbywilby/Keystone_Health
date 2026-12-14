run_target_fdroid() {
  local tag="$1" artifact="$2" sha256="$3" dry_run="$4"
  local appid="${FDROID_APPID:-com.keystone.health}"

  echo "[fdroid] tag=${tag} appid=${appid} sha256=${sha256} artifact=${artifact}"
  if [ "${dry_run}" -eq 1 ]; then
    echo "[fdroid] DRY-RUN: fdroid rewritemeta ${appid}; fdroid lint ${appid}; fdroid build -v -l ${appid}"
    return 0
  fi

  if ! command -v fdroid >/dev/null 2>&1; then
    echo "[fdroid] ERROR: 'fdroid' CLI not found in PATH" >&2
    return 1
  fi

  fdroid rewritemeta "${appid}"
  fdroid lint "${appid}"
  if [ "${FDROID_RUN_BUILD:-0}" -eq 1 ]; then
    fdroid build -v -l "${appid}"
  else
    echo "[fdroid] SKIP: set FDROID_RUN_BUILD=1 to execute 'fdroid build -v -l ${appid}'"
  fi
}
