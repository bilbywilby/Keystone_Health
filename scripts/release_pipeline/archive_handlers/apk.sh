unpack_apk() {
  local artifact="$1"
  local dest="$2"
  if ! command -v unzip >/dev/null 2>&1; then
    echo "[apk] ERROR: 'unzip' not found in PATH" >&2
    return 1
  fi
  unzip -t "${artifact}" >/dev/null
  unzip -q "${artifact}" -d "${dest}"
  chmod -R u+rwX,go-rwx "${dest}"
}
