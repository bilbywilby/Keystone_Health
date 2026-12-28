#!/bin/sh
# Read-only local integrity audit, serialized with flock so concurrent
# Termux / USB-C sync runs cannot race on MANIFEST.sha256 or the bundle
# sidecars.
#
#   sh scripts/audit_local_integrity.sh            # friendly: skips what is absent
#   sh scripts/audit_local_integrity.sh --strict   # CI gate: require sidecars,
#                                                 # 0600 modes, no symlinks
#
# Both modes verify MANIFEST.sha256 (when present) and every
# backups/*.bundle.sha256 sidecar. Sidecar targets may be absolute, home- or
# bundle-relative, but they must resolve inside the bundle directory and must
# not be symlinks. Never writes to the repository; the only file opened for
# writing is the lock file in the git common dir.
#
# Exit: 0 all verified (or skipped), 1 mismatch/unsafe path/missing in strict
# mode, 2 lock timeout.
set -eu
umask 077

strict=0
case "${1:-}" in
  "") ;;
  --strict) strict=1 ;;
  *)
    printf 'usage: %s [--strict]\n' "$0" >&2
    exit 2
    ;;
esac

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$repo_root"
git_common_dir="$(cd "$(git rev-parse --git-common-dir)" && pwd)"
lock_file="${git_common_dir}/keystone-manifest-audit.lock"
wait_seconds="${KEYSTONE_AUDIT_LOCK_WAIT:-30}"

for cmd in git flock sha256sum stat python3; do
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
  if python3 scripts/verify_manifest.py "$repo_root" >/dev/null 2>&1; then
    printf 'OK: MANIFEST.sha256 verified\n'
  else
    python3 scripts/verify_manifest.py "$repo_root" >&2 || true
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

if [ -z "$bundle_dir" ] || [ ! -d "$bundle_dir" ]; then
  if [ "$strict" -eq 1 ]; then
    printf 'FAIL: no bundle directory (backups/ or KEYSTONE_BUNDLE_DIR)\n' >&2
    exit 1
  fi
  printf 'SKIP: no bundle directory\n'
else
  bundle_root="$(cd "$bundle_dir" && pwd -P)"

  if [ "$strict" -eq 1 ] && find "$bundle_root" -type l | grep -q .; then
    printf 'FAIL: symlink detected under %s\n' "$bundle_root" >&2
    status=1
  fi

  found_sidecar=0
  for sidecar in "$bundle_root"/*.bundle.sha256; do
    [ -e "$sidecar" ] || continue
    found_sidecar=1

    if [ -L "$sidecar" ] || [ ! -f "$sidecar" ]; then
      printf 'FAIL: sidecar is missing, not a file or a symlink: %s\n' "$sidecar" >&2
      status=1
      continue
    fi

    if [ "$strict" -eq 1 ]; then
      mode="$(stat -c '%a' "$sidecar" 2>/dev/null || stat -f '%Lp' "$sidecar" 2>/dev/null || echo unknown)"
      if [ "$mode" != "600" ]; then
        printf 'FAIL: sidecar mode %s (expected 600): %s\n' "$mode" "$sidecar" >&2
        status=1
        continue
      fi
    fi

    line_count=0
    while IFS= read -r line || [ -n "$line" ]; do
      line="${line%$(printf '\r')}"
      case "$line" in
        ""|\#*) continue ;;
      esac
      line_count=$((line_count + 1))

      expected="$(printf '%s' "$line" | cut -c1-64)"
      raw_target="$(printf '%s' "$line" | cut -c67-)"
      case "$expected" in
        *[!0-9a-f]*|"")
          printf 'FAIL: malformed sidecar entry in %s: %s\n' "$sidecar" "$line" >&2
          status=1
          continue
          ;;
      esac
      if [ "${#expected}" -ne 64 ] || [ -z "$raw_target" ]; then
        printf 'FAIL: malformed sidecar entry in %s: %s\n' "$sidecar" "$line" >&2
        status=1
        continue
      fi

      case "$raw_target" in
        /*) resolved="$raw_target" ;;
        *) resolved="$bundle_root/$raw_target" ;;
      esac

      target_dir="$(dirname "$resolved")"
      if [ ! -d "$target_dir" ]; then
        printf 'FAIL: target directory missing for %s\n' "$raw_target" >&2
        status=1
        continue
      fi
      # Canonicalize the directory so ../ and symlinked parents cannot escape.
      real_dir="$(cd "$target_dir" && pwd -P)"
      real_target="${real_dir}/$(basename "$resolved")"

      case "$real_target" in
        "$bundle_root"/*) ;;
        *)
          printf 'FAIL: sidecar target escapes %s: %s\n' "$bundle_root" "$raw_target" >&2
          status=1
          continue
          ;;
      esac

      if [ ! -f "$real_target" ] || [ -L "$real_target" ]; then
        printf 'FAIL: missing or symlinked bundle target: %s\n' "$real_target" >&2
        status=1
        continue
      fi

      if ( cd "$real_dir" && printf '%s  %s\n' "$expected" "$(basename "$real_target")" | LC_ALL=C sha256sum -c --status - ); then
        printf 'OK: %s\n' "$(basename "$sidecar")"
      else
        printf 'FAIL: digest mismatch for %s\n' "$(basename "$sidecar")" >&2
        status=1
      fi
    done < "$sidecar"

    if [ "$line_count" -eq 0 ]; then
      printf 'FAIL: empty sidecar: %s\n' "$sidecar" >&2
      status=1
    fi
  done

  if [ "$found_sidecar" -eq 0 ]; then
    if [ "$strict" -eq 1 ]; then
      printf 'FAIL: no .bundle.sha256 sidecars in %s\n' "$bundle_root" >&2
      status=1
    else
      printf 'NOTE: no .bundle.sha256 sidecars in %s\n' "$bundle_root"
    fi
  fi
fi

if [ "$status" -eq 0 ] && [ "$strict" -eq 1 ]; then
  printf 'SIDECARS_CI_OK\n'
fi
exit "$status"
