run_target_annas_archive() {
  local tag="$1" artifact="$2" sha256="$3" dry_run="$4"

  echo "[annas_archive] tag=${tag} sha256=${sha256} artifact=${artifact}"
  if [ "${dry_run}" -eq 1 ]; then
    echo "[annas_archive] DRY-RUN: no direct automated upload API; archival record only."
    return 0
  fi

  echo "[annas_archive] NOTE: Anna's Archive is an external archival index, not a binary push target."
  echo "[annas_archive] Recorded digest ${sha256} for ${tag} ($(basename "${artifact}"))."
}
