run_target_steam() {
  local tag="$1" artifact="$2" sha256="$3" dry_run="$4"
  local vdf_path="${STEAM_APP_BUILD_VDF:-}"

  echo "[steam] tag=${tag} sha256=${sha256} artifact=${artifact}"
  if [ "${dry_run}" -eq 1 ]; then
    echo "[steam] DRY-RUN: steamcmd +login <user> +run_app_build ${vdf_path:-<app_build.vdf>} +quit"
    return 0
  fi

  if ! command -v steamcmd >/dev/null 2>&1; then
    echo "[steam] ERROR: 'steamcmd' not found in PATH" >&2
    return 1
  fi
  if [ -z "${vdf_path}" ] || [ ! -f "${vdf_path}" ]; then
    echo "[steam] ERROR: STEAM_APP_BUILD_VDF is unset or missing ('${vdf_path}')" >&2
    return 1
  fi
  if [ -n "${STEAM_PASSWORD:-}" ]; then
    echo "[steam] Refusing STEAM_PASSWORD in the environment/argv; use a cached steamcmd login." >&2
    return 1
  fi
  if [ -z "${STEAM_USER:-}" ]; then
    echo "[steam] ERROR: STEAM_USER is not set" >&2
    return 1
  fi

  steamcmd +login "${STEAM_USER}" +run_app_build "${vdf_path}" +quit
}
