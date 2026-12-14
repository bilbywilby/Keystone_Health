run_target_internet_archive() {
  local tag="$1" artifact="$2" sha256="$3" dry_run="$4"
  local item_id="${IA_ITEM_ID:-keystone-health-${tag}}"

  if [ -L "${artifact}" ] || [ ! -f "${artifact}" ]; then
    echo "[internet_archive] ERROR: artifact missing or is a symlink: ${artifact}" >&2
    return 1
  fi

  local artifact_dir artifact_name stage_dir verify_dir sidecar_name sidecar_path
  artifact_dir="$(cd "$(dirname "${artifact}")" && pwd)"
  artifact_name="$(basename "${artifact}")"
  stage_dir="${TMPDIR:-/tmp}/release_pipeline/${tag}/internet_archive"
  verify_dir="${stage_dir}/verify"
  sidecar_name="${artifact_name}.sha256"
  sidecar_path="${stage_dir}/${sidecar_name}"

  mkdir -p "${verify_dir}"
  chmod 0700 "${TMPDIR:-/tmp}/release_pipeline" \
    "${TMPDIR:-/tmp}/release_pipeline/${tag}" "${stage_dir}" "${verify_dir}"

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

  echo "[internet_archive] item=${item_id} tag=${tag} artifact=${artifact_name} sidecar=${sidecar_name} sha256=${sha256}"

  if [ "${dry_run}" -eq 1 ]; then
    echo "[internet_archive] DRY-RUN: would run 'ia upload ${item_id} ${artifact} ${sidecar_path} --checksum'"
    echo "[internet_archive] DRY-RUN: would download '${artifact_name}' and '${sidecar_name}' from '${item_id}' into '${verify_dir}' and run sha256sum -c '${sidecar_name}'"
    return 0
  fi

  if ! command -v ia >/dev/null 2>&1; then
    echo "[internet_archive] ERROR: 'ia' CLI not found in PATH" >&2
    return 1
  fi

  ia upload "${item_id}" \
    "${artifact}" \
    "${sidecar_path}" \
    --metadata="mediatype:software" \
    --metadata="title:Keystone Health ${tag}" \
    --metadata="description:Release ${tag} (SHA-256: ${sha256})" \
    --checksum

  local attempt
  for attempt in 1 2 3; do
    rm -rf "${verify_dir}"
    mkdir -p "${verify_dir}"
    chmod 0700 "${verify_dir}"
    if ia download "${item_id}" \
        "${artifact_name}" \
        "${sidecar_name}" \
        --destdir="${verify_dir}" \
        --no-directories \
      && (cd "${verify_dir}" && sha256sum -c "${sidecar_name}"); then
      echo "[internet_archive] Verified downloaded item assets in ${verify_dir}"
      return 0
    fi
    echo "[internet_archive] verification attempt ${attempt} failed; retrying" >&2
    sleep 2
  done

  echo "[internet_archive] ERROR: uploaded assets failed verification" >&2
  return 1
}
