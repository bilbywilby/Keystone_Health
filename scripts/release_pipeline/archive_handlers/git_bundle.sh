unpack_git_bundle() {
  local artifact="$1"
  local dest="$2"
  if ! command -v git >/dev/null 2>&1; then
    echo "[git_bundle] ERROR: 'git' not found in PATH" >&2
    return 1
  fi
  git init -q --bare "${dest}/bundle_check.git"
  git -C "${dest}/bundle_check.git" bundle verify "${artifact}"
}
