run_target_epic() {
  local tag="$1" artifact="$2" sha256="$3" dry_run="$4"
  local bpt_bin="${EPIC_BPT_BIN:-BuildPatchTool}"
  local args_file="${EPIC_BPT_ARGS_FILE:-}"

  echo "[epic] tag=${tag} sha256=${sha256} artifact=${artifact} bpt=${bpt_bin}"

  if [ -n "${args_file}" ]; then
    echo "[epic] mode=args-file ${args_file}"
  else
    echo "[epic] mode=env clientSecretEnvVar=EPIC_CLIENT_SECRET"
  fi

  if [ "${dry_run}" -eq 1 ]; then
    if [ -n "${args_file}" ]; then
      echo "[epic] DRY-RUN: ${bpt_bin} @${args_file}"
    else
      echo "[epic] DRY-RUN: ${bpt_bin} -mode=PatchGeneration -OrganizationId=<id> -ProductId=<id> -ArtifactId=<id> -ClientId=<id> -ClientSecretEnvVar=EPIC_CLIENT_SECRET -BuildVersion=${tag} -BuildRoot=<root> -CloudDir=<cloud>"
    fi
    return 0
  fi

  if [ -n "${args_file}" ]; then
    [ -f "${args_file}" ] || { echo "[epic] ERROR: args file missing: ${args_file}" >&2; return 1; }
    local mode
    mode="$(stat -c '%a' "${args_file}")"
    case "${mode}" in
      *[1-7]?|*[1-7])
        echo "[epic] ERROR: BPT args file must be 0600 (mode ${mode}); it can contain a client secret." >&2
        return 1
        ;;
    esac
    command -v "${bpt_bin}" >/dev/null 2>&1 || { echo "[epic] ERROR: '${bpt_bin}' not found" >&2; return 1; }
    "${bpt_bin}" @"${args_file}"
    return
  fi

  [ -n "${EPIC_CLIENT_SECRET:-}" ] || { echo "[epic] ERROR: EPIC_CLIENT_SECRET is not set" >&2; return 1; }
  local var
  for var in EPIC_ORG_ID EPIC_PRODUCT_ID EPIC_ARTIFACT_ID EPIC_CLIENT_ID EPIC_BUILD_ROOT EPIC_CLOUD_DIR EPIC_APP_LAUNCH; do
    if [ -z "${!var:-}" ]; then
      echo "[epic] ERROR: ${var} is not set" >&2
      return 1
    fi
  done
  command -v "${bpt_bin}" >/dev/null 2>&1 || { echo "[epic] ERROR: '${bpt_bin}' not found" >&2; return 1; }

  # The secret stays in the environment; only its variable name is on argv.
  "${bpt_bin}" \
    -mode=PatchGeneration \
    -OrganizationId="${EPIC_ORG_ID}" \
    -ProductId="${EPIC_PRODUCT_ID}" \
    -ArtifactId="${EPIC_ARTIFACT_ID}" \
    -ClientId="${EPIC_CLIENT_ID}" \
    -ClientSecretEnvVar="EPIC_CLIENT_SECRET" \
    -BuildVersion="${tag}" \
    -AppLaunch="${EPIC_APP_LAUNCH}" \
    -AppArgs="${EPIC_APP_ARGS:-}" \
    -BuildRoot="${EPIC_BUILD_ROOT}" \
    -CloudDir="${EPIC_CLOUD_DIR}"
}
