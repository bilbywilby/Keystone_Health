#!/bin/sh
# Read-only local integrity audit, serialized with flock so concurrent
# Termux / USB-C sync runs cannot race on MANIFEST.sha256 or the bundle
# sidecars. Verifies:
#   * MANIFEST.sha256 against the working tree (when present),
#   * every backups/*.bundle.sha256 sidecar against its bundle.
# Never writes to the repository; the only file it opens for writing is the
# lock file inside the git common dir. Symlinked paths are refused.
#
# Usage: sh scripts/audit_local_integrity.sh
# Exit: 0 all verified/skipped, 1 mismatch or unsafe path, 2 lock timeout.
set -eu
umask 077

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$repo_root"
git_common_dir="$(cd "$(git rev-parse --git-common-dir)" && pwd)"
lock_file="${git_common_dir}/keystone-manifest-audit.lock"
wait_seconds="${KEYSTONE_AUDIT_LOCK_WAIT:-30}"

for cmd in git flock sha256sum; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    printf 'audit: missing required command: %s\n' "$cmd" >&2
    exit 1
  fi
done

if [ -L "$lock_file" ]; then
  printf 'audit: refusing symlinked lock file: %s\n' "$lock_file" >&2
  exit 1
fi

exec 9>"$lock_file"
if ! flock -w "$wait_seconds" 9; then
  printf 'audit: timed out after %ss waiting for %s\n' "$wait_seconds" "$lock_file" >&2
  exit 2
fi

status=0

if [ -e MANIFEST.sha256 ]; then
  if [ -L MANIFEST.sha256 ]; then
    printf 'audit: refusing symlinked MANIFEST.sha256\n' >&2
    exit 1
  fi
  if LC_ALL=C sha256sum -c --quiet MANIFEST.sha256; then
    printf 'OK: MANIFEST.sha256 verified\n'
  else
    printf 'FAIL: MANIFEST.sha256 mismatch\n' >&2
    status=1
  fi
else
  printf 'SKIP: no MANIFEST.sha256\n'
fi

bundle_dir="${KEYSTONE_BUNDLE_DIR:-}"
if [ -z "$bundle_dir" ]; then
  if [ -d "backups" ]; then
    bundle_dir="backups"
  elif [ -d "${HOME:-}/backups" ]; then
    bundle_dir="${HOME}/backups"
  fi
fi

if [ -n "$bundle_dir" ] && [ -d "$bundle_dir" ]; then
  found_sidecar=0
  for sidecar in "$bundle_dir"/*.bundle.sha256; do
    [ -e "$sidecar" ] || continue
    found_sidecar=1
    if [ -L "$sidecar" ]; then
      printf 'audit: refusing symlinked sidecar: %s\n' "$sidecar" >&2
      status=1
      continue
    fi
    bundle_file="${sidecar%.sha256}"
    if [ ! -f "$bundle_file" ] || [ -L "$bundle_file" ]; then
      printf 'audit: missing or symlinked bundle for sidecar: %s\n' "$sidecar" >&2
      status=1
      continue
    fi
    if ( cd "$bundle_dir" && LC_ALL=C sha256sum -c --quiet "$(basename "$sidecar")" ); then
      printf 'OK: %s\n' "$(basename "$sidecar")"
    else
      printf 'FAIL: %s\n' "$(basename "$sidecar")" >&2
      status=1
    fi
  done
  if [ "$found_sidecar" -eq 0 ]; then
    printf 'NOTE: no .bundle.sha256 sidecars in %s\n' "$bundle_dir"
  fi
else
  printf 'SKIP: no bundle directory\n'
fi

exit "$status"
