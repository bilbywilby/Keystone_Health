#!/usr/bin/env bash
# Cut a release: pre-flight checks, changelog entry, manifest refresh, one
# commit, annotated tag. Nothing is written until every check passes.
#
# Usage: cut_release.sh <version> [--push]
# Example: cut_release.sh 0.2.2 --push
set -euo pipefail
umask 077

VERSION="${1:?usage: $0 <version> [--push]}"
PUSH=0
if [ "${2:-}" = "--push" ]; then
  PUSH=1
fi

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"
if [ -L "$REPO_ROOT" ]; then
  echo "error: refusing symlinked repository root: $REPO_ROOT" >&2
  exit 1
fi

TAG="v${VERSION}"
GRADLE="android/app/build.gradle.kts"
CHANGELOG="CHANGELOG.md"
MANIFEST="MANIFEST.sha256"

# --- pre-flight: no writes before all checks pass -------------------------

if git rev-parse -q --verify "refs/tags/${TAG}" >/dev/null; then
  echo "error: tag ${TAG} already exists at $(git rev-parse --short "${TAG}^{commit}")" >&2
  exit 1
fi

if [ -n "$(git status --porcelain)" ]; then
  echo "error: working tree is not clean; commit or stash changes first" >&2
  exit 1
fi

if [ ! -f "$GRADLE" ]; then
  echo "error: missing $GRADLE" >&2
  exit 1
fi

read_version() {
  local content="$1"
  local field="$2"
  if [ "$field" = "code" ]; then
    printf '%s\n' "$content" |
      sed -nE 's/^[[:space:]]*versionCode[[:space:]]*=[[:space:]]*([0-9]+).*/\1/p' |
      head -n1
  else
    printf '%s\n' "$content" |
      sed -nE 's/^[[:space:]]*versionName[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' |
      head -n1
  fi
}

CODE="$(read_version "$(cat "$GRADLE")" code)"
NAME="$(read_version "$(cat "$GRADLE")" name)"
if [ -z "$CODE" ] || [ -z "$NAME" ]; then
  echo "error: could not parse versionCode/versionName from $GRADLE" >&2
  exit 1
fi
if [ "$NAME" != "$VERSION" ]; then
  echo "error: versionName ${NAME} does not match requested ${VERSION}" >&2
  exit 1
fi

MAX_CODE=0
MAX_TAG=""
while IFS= read -r other; do
  [ -n "$other" ] || continue
  [ "$other" = "$TAG" ] && continue
  other_commit="$(git rev-parse "refs/tags/${other}^{commit}" 2>/dev/null)" || continue
  other_content="$(git show "${other_commit}:${GRADLE}" 2>/dev/null)" || continue
  other_code="$(read_version "$other_content" code)"
  [ -n "$other_code" ] || continue
  if [ "$other_code" -gt "$MAX_CODE" ]; then
    MAX_CODE="$other_code"
    MAX_TAG="$other"
  fi
done < <(git tag -l 'v*' --sort=refname)

if [ "$CODE" -le "$MAX_CODE" ]; then
  echo "error: versionCode ${CODE} is not greater than ${MAX_CODE} (${MAX_TAG})" >&2
  exit 1
fi

# --- changelog (only when the section is missing) ------------------------

TMP_ENTRY=""
TMP_MANIFEST=""
cleanup() {
  rm -f "${TMP_ENTRY:-}" "${TMP_MANIFEST:-}"
}
trap cleanup EXIT INT TERM HUP

if [ ! -f "$CHANGELOG" ] || ! grep -qE "^## \[${VERSION}\]" "$CHANGELOG"; then
  TMP_ENTRY="$(mktemp "${TMPDIR:-/tmp}/changelog.XXXXXX")"
  chmod 0600 "$TMP_ENTRY"
  {
    printf '## [%s] - %s\n\n### Changed\n\n- Release %s.\n\n' "$VERSION" "$(date +%F)" "$TAG"
    if [ -f "$CHANGELOG" ]; then
      cat "$CHANGELOG"
    else
      printf '# Changelog\n\n'
    fi
  } > "$TMP_ENTRY"
  mv -f "$TMP_ENTRY" "$CHANGELOG"
  TMP_ENTRY=""
  chmod 0600 "$CHANGELOG"
fi
# Stage first so git ls-files includes the changelog in the manifest.
git add -- "$CHANGELOG"

# --- manifest refresh (NUL-safe, self-excluding) -------------------------

TMP_MANIFEST="$(mktemp "${TMPDIR:-/tmp}/manifest.XXXXXX")"
chmod 0600 "$TMP_MANIFEST"
git ls-files -z |
  grep -zv '^MANIFEST\.sha256$' |
  LC_ALL=C sort -z |
  xargs -0 sha256sum > "$TMP_MANIFEST"
mv -f "$TMP_MANIFEST" "$MANIFEST"
TMP_MANIFEST=""
chmod 0600 "$MANIFEST"
sha256sum -c "$MANIFEST" >/dev/null
git add -- "$MANIFEST"

if git diff --cached --quiet; then
  echo "error: nothing changed; ${TAG} has no new release content" >&2
  exit 1
fi

git commit -m "chore(release): ${TAG}"
git tag -a "$TAG" -m "Release ${TAG}"
echo "created commit $(git rev-parse --short HEAD) and tag ${TAG}"

if [ "$PUSH" -eq 1 ]; then
  for remote in $(git remote); do
    git push "$remote" HEAD
    git push "$remote" "refs/tags/${TAG}"
  done
fi
