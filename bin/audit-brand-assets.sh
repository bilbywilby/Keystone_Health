#!/usr/bin/env bash
# Audit DevHound brand assets in target repositories.
# Prints [OK], [STALE] or [MISSING] per target; exits non-zero unless all are OK.
set -euo pipefail
umask 077

EZ_BRAND_DIR="${EZ_BRAND_DIR:-$HOME/Ez_Brand}"
EZ_BRAND_LOGO="${EZ_BRAND_LOGO:-IMG_20260805_103823.jpg}"
LOGO_SRC="$EZ_BRAND_DIR/$EZ_BRAND_LOGO"
LOGO_EXT="${EZ_BRAND_LOGO##*.}"

DEFAULT_TARGETS=(
  "tech-ref-portal"
  "pa_audit"
  "ez_saas"
  "projects/xlean-omega"
  "Pennsylvania_Health_Insurance_November_2026"
  "keystone-health-public"
)

if [ "$#" -gt 0 ]; then
  targets=("$@")
else
  targets=()
  for name in "${DEFAULT_TARGETS[@]}"; do
    case "$name" in
      /*) targets+=("$name") ;;
      *) targets+=("$HOME/$name") ;;
    esac
  done
fi

refuse_symlink() {
  local target="$1"
  if [ -L "$target" ]; then
    printf 'error: refusing symlink: %s\n' "$target" >&2
    exit 1
  fi
}

sha256_file() {
  local path="$1"
  refuse_symlink "$path"
  if command -v sha256sum >/dev/null 2>&1; then
    LC_ALL=C sha256sum -- "$path" | awk '{print tolower($1)}'
  elif command -v shasum >/dev/null 2>&1; then
    LC_ALL=C shasum -a 256 -- "$path" | awk '{print tolower($1)}'
  else
    LC_ALL=C python3 - "$path" << 'PYEOF'
import hashlib, sys
h = hashlib.sha256()
with open(sys.argv[1], "rb") as fh:
    for chunk in iter(lambda: fh.read(65536), b""):
        h.update(chunk)
print(h.hexdigest())
PYEOF
  fi
}

refuse_symlink "$EZ_BRAND_DIR"
refuse_symlink "$LOGO_SRC"
if [ ! -f "$LOGO_SRC" ]; then
  printf 'error: reference logo not found: %s\n' "$LOGO_SRC" >&2
  exit 1
fi
expected_sum="$(sha256_file "$LOGO_SRC")"

status=0
for target in "${targets[@]}"; do
  if [ -L "$target" ]; then
    printf '[MISSING] %s (symlink refused)\n' "$target"
    status=1
    continue
  fi
  if [ ! -d "$target" ]; then
    printf '[MISSING] %s (target directory not found)\n' "$target"
    status=1
    continue
  fi

  logo_dst="$target/assets/brand/logo.$LOGO_EXT"
  if [ -L "$logo_dst" ] || [ ! -f "$logo_dst" ]; then
    printf '[MISSING] %s\n' "$logo_dst"
    status=1
    continue
  fi

  actual_sum="$(sha256_file "$logo_dst")"
  if [ "$actual_sum" = "$expected_sum" ]; then
    printf '[OK] %s %s\n' "$logo_dst" "$actual_sum"
  else
    printf '[STALE] %s expected=%s actual=%s\n' "$logo_dst" "$expected_sum" "$actual_sum"
    status=1
  fi

  if [ -d "$target/.git" ]; then
    dirty="$(git -C "$target" status --porcelain -- assets/brand .brand 2>/dev/null || true)"
    if [ -n "$dirty" ]; then
      printf 'warning: uncommitted brand changes in %s\n' "$target" >&2
    fi
  fi
done

exit "$status"
