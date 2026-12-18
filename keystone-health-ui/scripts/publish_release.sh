#!/usr/bin/env bash
# Idempotent GitHub release publisher: create -> upload -> edit -> verify.
#
# A single `gh release create --attach` call can exit 1 without a readable
# reason, so this script splits the steps and makes each one repeatable.
#
# Usage: publish_release.sh TAG TITLE NOTES_FILE [ASSET ...]
set -euo pipefail
umask 077

[ $# -ge 3 ] || { echo "usage: $0 TAG TITLE NOTES_FILE [ASSET ...]" >&2; exit 1; }
TAG=$1
TITLE=$2
NOTES_FILE=$3
shift 3
ASSETS=("$@")

REPO_ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$REPO_ROOT"

gh auth status >/dev/null 2>&1 || { echo "ERROR: gh is not authenticated" >&2; exit 1; }
[ -f "$NOTES_FILE" ] || { echo "ERROR: notes file not found: $NOTES_FILE" >&2; exit 1; }

if gh release view "$TAG" >/dev/null 2>&1; then
    echo "==> release $TAG exists; reusing it"
else
    echo "==> creating release $TAG"
    gh release create "$TAG" --title "$TITLE" --notes "pending upload" --prerelease
fi

for asset in "${ASSETS[@]}"; do
    [ -f "$asset" ] || { echo "ERROR: asset not found: $asset" >&2; exit 1; }
    name=$(basename "$asset")
    digest=$(sha256sum "$asset" | awk '{print $1}')
    echo "==> asset $name sha256=$digest"
    if gh release view "$TAG" --json assets -q '.assets[].name' | grep -qx "$name"; then
        echo "    already attached; skipping upload"
    else
        echo "    uploading"
        gh release upload "$TAG" "$asset"
    fi
done

echo "==> updating notes"
gh release edit "$TAG" --notes-file "$NOTES_FILE"

echo "==> verifying"
gh release view "$TAG" --json tagName,isPrerelease,assets \
    -q '"\(.tagName) prerelease=\(.isPrerelease) assets=\([.assets[].name])"'
echo "RELEASE_OK"
