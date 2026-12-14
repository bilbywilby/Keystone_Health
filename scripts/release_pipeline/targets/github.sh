run_target_github() {
  local tag="$1" artifact="$2" sha256="$3" dry_run="$4"
  local repo="${GITHUB_REPO:-bilbywilby/Keystone_Health}"

  if [ -L "${artifact}" ] || [ ! -f "${artifact}" ]; then
    echo "[github] ERROR: artifact missing or is a symlink: ${artifact}" >&2
    return 1
  fi

  local artifact_dir artifact_name stage_dir verify_dir sidecar_name sidecar_path
  artifact_dir="$(cd "$(dirname "${artifact}")" && pwd)"
  artifact_name="$(basename "${artifact}")"
  stage_dir="${TMPDIR:-/tmp}/release_pipeline/${tag}/github"
  verify_dir="${stage_dir}/verify"
  sidecar_name="${artifact_name}.sha256"
  sidecar_path="${stage_dir}/${sidecar_name}"

  mkdir -p "${verify_dir}"
  chmod 0700 "${TMPDIR:-/tmp}/release_pipeline" \
    "${TMPDIR:-/tmp}/release_pipeline/${tag}" "${stage_dir}" "${verify_dir}"

  # The orchestrator's verified manifest already has sidecar format; reuse it.
  if [ -n "${RELEASE_MANIFEST:-}" ] && [ -f "${RELEASE_MANIFEST}" ]; then
    cp "${RELEASE_MANIFEST}" "${sidecar_path}"
  else
    printf '%s  %s\n' "${sha256}" "${artifact_name}" >"${sidecar_path}"
  fi
  chmod 0600 "${sidecar_path}"

  (
    cd "${artifact_dir}"
    sha256sum -c "${sidecar_path}"
  )

  echo "[github] repo=${repo} tag=${tag} artifact=${artifact_name} sidecar=${sidecar_name} sha256=${sha256}"

  if [ "${dry_run}" -eq 1 ]; then
    echo "[github] DRY-RUN: would upload '${artifact}' and '${sidecar_path}' to release '${tag}' on '${repo}'"
    echo "[github] DRY-RUN: would download '${artifact_name}' and '${sidecar_name}' to '${verify_dir}' and run sha256sum -c '${sidecar_name}'"
    return 0
  fi

  if ! command -v gh >/dev/null 2>&1; then
    echo "[github] ERROR: 'gh' CLI not found in PATH" >&2
    return 1
  fi

  if gh release view "${tag}" --repo "${repo}" >/dev/null 2>&1; then
    gh release upload "${tag}" "${artifact}" "${sidecar_path}" \
      --repo "${repo}" \
      --clobber
  else
    gh release create "${tag}" "${artifact}" "${sidecar_path}" \
      --repo "${repo}" \
      --verify-tag \
      --title "${tag}" \
      --notes "Release ${tag} (SHA-256: ${sha256})"
  fi

  local attempt
  for attempt in 1 2 3; do
    rm -rf "${verify_dir}"
    mkdir -p "${verify_dir}"
    chmod 0700 "${verify_dir}"
    if gh release download "${tag}" \
        --repo "${repo}" \
        --pattern "${artifact_name}" \
        --pattern "${sidecar_name}" \
        --dir "${verify_dir}" \
        --clobber \
      && (cd "${verify_dir}" && sha256sum -c "${sidecar_name}"); then
      echo "[github] Verified downloaded release assets in ${verify_dir}"
      return 0
    fi
    echo "[github] verification attempt ${attempt} failed; retrying" >&2
    sleep 2
  done

  echo "[github] ERROR: uploaded assets failed verification" >&2
  return 1
}
