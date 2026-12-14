unpack_tar_zst() {
  local artifact="$1"
  local dest="$2"
  if ! command -v zstd >/dev/null 2>&1; then
    echo "[tar_zst] ERROR: 'zstd' not found in PATH" >&2
    return 1
  fi
  tar --zstd -tf "${artifact}" >/dev/null
  tar --zstd -xf "${artifact}" -C "${dest}"
  chmod -R u+rwX,go-rwx "${dest}"
}
