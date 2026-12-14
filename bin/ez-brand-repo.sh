#!/usr/bin/env bash
# Deploy DevHound brand assets into a target repository.
# Dry run by default; use --apply to write, --with-meta for .brand/ metadata,
# --commit to create a Git commit in the target repository.
set -euo pipefail
umask 077

usage() {
  printf 'usage: %s <target-repo> [--apply] [--with-meta] [--commit]\n' "${0##*/}" >&2
  exit 2
}

refuse_symlink() {
  local target="$1"
  if [ -L "$target" ]; then
    printf 'error: refusing symlink: %s\n' "$target" >&2
    exit 1
  fi
}

ensure_dir_0700() {
  local dir="$1"
  refuse_symlink "$dir"
  mkdir -p -- "$dir"
  refuse_symlink "$dir"
  chmod 0700 -- "$dir"
}

TARGET=""
APPLY=0
WITH_META=0
COMMIT=0
for arg in "$@"; do
  case "$arg" in
    --apply) APPLY=1 ;;
    --with-meta) WITH_META=1 ;;
    --commit) COMMIT=1 ;;
    -h|--help) usage ;;
    -*) printf 'error: unknown option: %s\n' "$arg" >&2; usage ;;
    *)
      if [ -n "$TARGET" ]; then
        printf 'error: only one target repository is supported\n' >&2
        usage
      fi
      TARGET="$arg"
      ;;
  esac
done
[ -n "$TARGET" ] || usage

EZ_BRAND_DIR="${EZ_BRAND_DIR:-$HOME/Ez_Brand}"
EZ_BRAND_LOGO="${EZ_BRAND_LOGO:-IMG_20260805_103823.jpg}"
LOGO_SRC="$EZ_BRAND_DIR/$EZ_BRAND_LOGO"
LOGO_EXT="${EZ_BRAND_LOGO##*.}"

refuse_symlink "$TARGET"
[ -d "$TARGET" ] || { printf 'error: target is not a directory: %s\n' "$TARGET" >&2; exit 1; }
refuse_symlink "$EZ_BRAND_DIR"
[ -d "$EZ_BRAND_DIR" ] || { printf 'error: brand directory not found: %s\n' "$EZ_BRAND_DIR" >&2; exit 1; }
refuse_symlink "$LOGO_SRC"
[ -f "$LOGO_SRC" ] || { printf 'error: brand logo not found: %s\n' "$LOGO_SRC" >&2; exit 1; }

# Never brand the brand source itself (directly, with a trailing slash, or via a link).
TARGET_REAL="$(cd -- "$TARGET" && pwd -P)"
BRAND_REAL="$(cd -- "$EZ_BRAND_DIR" && pwd -P)"
if [ "$TARGET_REAL" = "$BRAND_REAL" ]; then
  printf 'error: refusing to brand the brand source directory: %s\n' "$TARGET" >&2
  exit 1
fi

BRAND_DST_DIR="$TARGET/assets/brand"
LOGO_DST="$BRAND_DST_DIR/logo.$LOGO_EXT"
META_DST_DIR="$TARGET/.brand"
META_FILES=(DevHound.json Pond_Funding.json TRADEMARK.md)

refuse_symlink "$TARGET/assets"
refuse_symlink "$BRAND_DST_DIR"
refuse_symlink "$LOGO_DST"
refuse_symlink "$META_DST_DIR"

printf 'target: %s\n' "$TARGET"
printf 'logo:   %s -> %s\n' "$LOGO_SRC" "$LOGO_DST"
if [ "$WITH_META" -eq 1 ]; then
  printf 'meta:   %s -> %s/\n' "${META_FILES[*]}" "$META_DST_DIR"
fi
if [ "$APPLY" -eq 0 ]; then
  printf 'dry run: nothing written (pass --apply)\n'
  exit 0
fi

STAGE_DIR="$(mktemp -d "${TMPDIR:-/tmp}/ez-brand.XXXXXX")"
chmod 0700 "$STAGE_DIR"
trap 'rm -rf -- "$STAGE_DIR"' EXIT

staged_logo="$STAGE_DIR/logo.$LOGO_EXT"
cat -- "$LOGO_SRC" > "$staged_logo"
chmod 0600 "$staged_logo"

ensure_dir_0700 "$TARGET/assets"
ensure_dir_0700 "$BRAND_DST_DIR"
mv -f -- "$staged_logo" "$LOGO_DST"
chmod 0600 "$LOGO_DST"
printf '[OK] deployed %s\n' "$LOGO_DST"

if [ "$WITH_META" -eq 1 ]; then
  ensure_dir_0700 "$META_DST_DIR"
  for meta in "${META_FILES[@]}"; do
    src="$EZ_BRAND_DIR/$meta"
    dst="$META_DST_DIR/$meta"
    refuse_symlink "$src"
    refuse_symlink "$dst"
    if [ ! -f "$src" ]; then
      printf 'warning: metadata source missing, skipped: %s\n' "$src" >&2
      continue
    fi
    staged="$STAGE_DIR/$meta"
    cat -- "$src" > "$staged"
    chmod 0600 "$staged"
    mv -f -- "$staged" "$dst"
    chmod 0600 "$dst"
    printf '[OK] deployed %s\n' "$dst"
  done
fi

if [ "$COMMIT" -eq 1 ]; then
  if ! git -C "$TARGET" rev-parse --git-dir >/dev/null 2>&1; then
    printf 'error: --commit needs a Git repository: %s\n' "$TARGET" >&2
    exit 1
  fi
  paths=(assets/brand)
  [ -d "$META_DST_DIR" ] && paths+=(".brand")
  git -C "$TARGET" add -- "${paths[@]}"
  if git -C "$TARGET" diff --cached --quiet; then
    printf 'nothing to commit\n'
  else
    git -C "$TARGET" commit -q -m "chore(brand): update DevHound brand assets"
    printf '[OK] committed brand assets\n'
  fi
fi
