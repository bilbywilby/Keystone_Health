#!/usr/bin/env bash
# Build and verify an F-Droid repository in Ubuntu (WSL2 or native).
set -euo pipefail
umask 077

REPO_DIR="${FDROID_REPO_DIR:-$HOME/fdroid-repo}"
UPDATE_ARGS="${FDROID_UPDATE_ARGS:---create-metadata}"

if [ ! -d "$REPO_DIR" ]; then
    echo "Error: repository directory not found: $REPO_DIR" >&2
    exit 1
fi

if ! command -v fdroid >/dev/null 2>&1; then
    echo "Error: 'fdroid' command not found in PATH" >&2
    exit 1
fi

cd "$REPO_DIR"

# Lock down keystore/key material before and after signing.
while IFS= read -r -d '' keyfile; do
    chmod 0600 "$keyfile"
done < <(find "$REPO_DIR" -maxdepth 3 -type f \
    \( -name '*.keystore*' -o -name '*.jks' -o -name '*.p12' -o -name '*key*' \) \
    ! -name '*.pub*' ! -name '*.txt' -print0)

tmp_out="$(mktemp)"
trap 'rm -f "$tmp_out"' EXIT

# shellcheck disable=SC2086
fdroid update $UPDATE_ARGS 2>&1 | tee "$tmp_out"

OUT_DIR="$REPO_DIR/repo"
if [ ! -d "$OUT_DIR" ]; then
    echo "Error: output directory missing after fdroid update: $OUT_DIR" >&2
    exit 1
fi

# Directories 0755 and served files 0644 so Caddy can read them.
find "$OUT_DIR" -type d -exec chmod 0755 {} +
find "$OUT_DIR" -type f -exec chmod 0644 {} +

found_index=0
for idx in index-v2.json index-v1.json index-v1.jar index.jar; do
    if [ -f "$OUT_DIR/$idx" ]; then
        echo "[OK] Found index: $OUT_DIR/$idx ($(wc -c < "$OUT_DIR/$idx") bytes)"
        found_index=1
    fi
done

if [ "$found_index" -eq 0 ]; then
    echo "Error: no F-Droid index file found in $OUT_DIR" >&2
    exit 1
fi

# The index files do not reliably carry the signing certificate fingerprint;
# prefer the 'fdroid update' output, and fall back to the keystore itself.
fingerprint=""
if grep -Eqi 'fingerprint' "$tmp_out"; then
    fingerprint="$(grep -Eoi '([0-9A-F]{2}[[:space:]]*){16,32}|([0-9A-F]{4}[[:space:]]*){8,16}' "$tmp_out" | head -n 1 || true)"
fi

echo "----------------------------------------"
echo "Served repo path : $OUT_DIR"
if [ -n "$fingerprint" ]; then
    echo "Repo fingerprint : $fingerprint"
else
    echo "Repo fingerprint : see 'fdroid update' output above, or run:"
    echo "                   keytool -list -v -keystore <your-signing-key> | grep SHA256"
fi
echo "----------------------------------------"
