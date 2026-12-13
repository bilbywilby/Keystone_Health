#!/usr/bin/env bash
# Back up F-Droid signing keys with permission, fingerprint, and checksum gates.
set -euo pipefail
umask 077

REPO_DIR="${FDROID_REPO_DIR:-$HOME/fdroid-repo}"
KEY_DIR="${FDROID_KEY_DIR:-$REPO_DIR}"
BACKUP_DIR="${FDROID_BACKUP_DIR:-$HOME/fdroid-backups}"
EXPECTED_FP_FILE="${FDROID_EXPECTED_FP_FILE:-$REPO_DIR/.fdroid_repo_fingerprint}"
ARCHIVE_PREFIX="${FDROID_ARCHIVE_PREFIX:-fdroid-signing-keys}"

if [ ! -d "$KEY_DIR" ]; then
    echo "Error: key directory not found: $KEY_DIR" >&2
    exit 1
fi

mkdir -p "$BACKUP_DIR"
chmod 0700 "$BACKUP_DIR"

# Discover candidate signing key/keystore files, excluding public certs and notes.
mapfile -d '' -t KEY_FILES < <(
    find "$KEY_DIR" -maxdepth 3 -type f \
        \( -name '*.keystore*' -o -name '*.jks' -o -name '*.p12' \
           -o -name '*keystore*' -o -name '*signing*' \) \
        ! -name '*.pub*' ! -name '*.txt' ! -name '*.sha256' ! -name '*.gz' -print0
)

if [ "${#KEY_FILES[@]}" -eq 0 ]; then
    echo "Error: no F-Droid signing key or keystore files found under $KEY_DIR" >&2
    exit 1
fi

echo "=== 1. Verifying 0600 permissions on signing keys ==="
perm_ok=1
for kf in "${KEY_FILES[@]}"; do
    if [ -L "$kf" ]; then
        echo "Error: refusing symlink key path: $kf" >&2
        perm_ok=0
        continue
    fi
    mode="$(stat -c '%a' "$kf")"
    if [ "$mode" != "600" ]; then
        echo "Error: key file $kf has mode $mode (expected 600)" >&2
        perm_ok=0
    else
        echo "[OK] $kf (mode 0600)"
    fi
done

if [ "$perm_ok" -ne 1 ]; then
    echo "Hint: run 'chmod 0600 <file>' on non-600 key files before backing up." >&2
    exit 1
fi

echo "=== 2. Checking repository fingerprint ==="
actual_fp=""
if [ -d "$REPO_DIR" ] && command -v fdroid >/dev/null 2>&1; then
    tmp_update_log="$(mktemp)"
    trap 'rm -f "$tmp_update_log"' EXIT
    if (cd "$REPO_DIR" && fdroid update --create-metadata >"$tmp_update_log" 2>&1); then
        actual_fp="$(grep -Eoi '([0-9A-F]{2}[[:space:]]*){16,32}|([0-9A-F]{4}[[:space:]]*){8,16}' "$tmp_update_log" | head -n 1 | tr -s '[:space:]' ' ' | sed 's/^ //; s/ $//' || true)"
    fi
fi

# Fallback to keytool if a JKS/keystore file is present and fdroid did not report.
if [ -z "$actual_fp" ] && command -v keytool >/dev/null 2>&1; then
    for kf in "${KEY_FILES[@]}"; do
        case "$kf" in
            *.jks|*.keystore*)
                if out="$(keytool -list -v -keystore "$kf" -storepass:env FDROID_KEYSTORE_PASS 2>/dev/null)"; then
                    actual_fp="$(printf '%s\n' "$out" | grep -E 'SHA-?256:' | head -n 1 | sed 's/.*SHA-\{0,1\}256:[[:space:]]*//' || true)"
                fi
                ;;
        esac
        [ -n "$actual_fp" ] && break
    done
fi

if [ -n "${FDROID_REPO_FINGERPRINT:-}" ]; then
    actual_fp="$FDROID_REPO_FINGERPRINT"
fi

if [ -z "$actual_fp" ]; then
    echo "Error: could not determine repository/keystore fingerprint automatically." >&2
    echo "Set FDROID_REPO_FINGERPRINT or record it in $EXPECTED_FP_FILE before archiving." >&2
    exit 1
fi

echo "Current fingerprint : $actual_fp"

if [ -f "$EXPECTED_FP_FILE" ]; then
    expected_fp="$(tr -s '[:space:]' ' ' < "$EXPECTED_FP_FILE" | sed 's/^ //; s/ $//')"
    if [ "$actual_fp" != "$expected_fp" ]; then
        echo "Error: fingerprint mismatch against $EXPECTED_FP_FILE" >&2
        echo "  Expected: $expected_fp" >&2
        echo "  Actual  : $actual_fp" >&2
        exit 1
    fi
    echo "[OK] Fingerprint matches pinned record in $EXPECTED_FP_FILE"
else
    printf '%s\n' "$actual_fp" > "$EXPECTED_FP_FILE"
    chmod 0600 "$EXPECTED_FP_FILE"
    echo "[OK] Recorded initial fingerprint to $EXPECTED_FP_FILE (mode 0600)"
fi

echo "=== 3. Creating and verifying backup archive ==="
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
archive_path="$BACKUP_DIR/${ARCHIVE_PREFIX}-${timestamp}.tar.gz"
checksum_path="${archive_path}.sha256"

rel_paths=()
for kf in "${KEY_FILES[@]}"; do
    rel_paths+=("${kf#"$KEY_DIR"/}")
done

tar -czf "$archive_path" -C "$KEY_DIR" "${rel_paths[@]}"
chmod 0600 "$archive_path"

(
    cd "$BACKUP_DIR"
    sha256sum "$(basename "$archive_path")" > "$(basename "$checksum_path")"
    chmod 0600 "$(basename "$checksum_path")"
    sha256sum -c "$(basename "$checksum_path")"
)

tar -tzf "$archive_path" >/dev/null

echo "[OK] Backup archive created and verified:"
echo "     Archive  : $archive_path"
echo "     Checksum : $checksum_path"
