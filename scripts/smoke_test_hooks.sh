#!/usr/bin/env bash
# Smoke-test the real .githooks against a scratch clone and a bare remote.
# Verifies pre-commit (parity + manifest) and pre-push (parity + secret scan +
# v* tag invariants + [PRE-PUSH OK]) without touching the live repository.
set -euo pipefail
umask 077

SRC_REPO="$(git rev-parse --show-toplevel)"
if [ -L "$SRC_REPO" ] || [ ! -d "$SRC_REPO/.githooks" ]; then
  echo "error: invalid or symlinked repository root: $SRC_REPO" >&2
  exit 2
fi

TMP_BASE="${TMPDIR:-/tmp}"
mkdir -p "$TMP_BASE"
WORK_DIR="$(mktemp -d "${TMP_BASE%/}/hook_smoke.XXXXXX")"
chmod 0700 "$WORK_DIR"
cleanup() {
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT

REMOTE_BARE="$WORK_DIR/origin.git"
CLONE_DIR="$WORK_DIR/repo"
git init -q --bare --initial-branch=master "$REMOTE_BARE"
git clone -q "$REMOTE_BARE" "$CLONE_DIR"

# Copy the working tree (no .git), preserving modes.
tar -C "$SRC_REPO" --exclude='.git' -cf - . | tar -C "$CLONE_DIR" -xf -

# 0700 on directories and executables, 0600 on data files; never touch .git.
while IFS= read -r -d '' entry; do
  rel="${entry#"$CLONE_DIR"/}"
  case "$rel" in
    .git|.git/*) continue ;;
  esac
  if [ -L "$entry" ]; then
    echo "error: symlink in workspace: $entry" >&2
    exit 2
  fi
  if [ -d "$entry" ]; then
    chmod 0700 "$entry"
  elif [ -x "$entry" ]; then
    chmod 0700 "$entry"
  else
    chmod 0600 "$entry"
  fi
done < <(find "$CLONE_DIR" -mindepth 1 -print0)

git -C "$CLONE_DIR" config user.name "Hook Smoke Test"
git -C "$CLONE_DIR" config user.email "smoke@example.invalid"
git -C "$CLONE_DIR" config core.hooksPath ".githooks"
chmod 0700 "$CLONE_DIR/.githooks/pre-commit" "$CLONE_DIR/.githooks/pre-push"

# Isolate HOME so the hook's ~/bin parity check reads the clone's bin set,
# not the developer's real ~/bin.
SMOKE_HOME="$WORK_DIR/home"
mkdir -p "$SMOKE_HOME/bin"
chmod 0700 "$SMOKE_HOME" "$SMOKE_HOME/bin"
cp -a "$CLONE_DIR/bin/." "$SMOKE_HOME/bin/"

git -C "$CLONE_DIR" add -A
HOME="$SMOKE_HOME" git -C "$CLONE_DIR" commit -m "chore: smoke test baseline" >/dev/null

VERSION_NAME="$(
  sed -nE 's/^[[:space:]]*versionName[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' \
    "$CLONE_DIR/android/app/build.gradle.kts" | head -n1
)"
if [ -z "$VERSION_NAME" ]; then
  echo "error: could not read versionName" >&2
  exit 2
fi
# The tag invariant requires tag == "v" + versionName.
TAG="v${VERSION_NAME}"
git -C "$CLONE_DIR" tag -a "$TAG" -m "Smoke test ${TAG}"

PUSH_LOG="$WORK_DIR/push.log"
: > "$PUSH_LOG"
chmod 0600 "$PUSH_LOG"

set +e
HOME="$SMOKE_HOME" git -C "$CLONE_DIR" push -u origin HEAD:refs/heads/master --tags >"$PUSH_LOG" 2>&1
push_rc=$?
set -e

if ! grep -q '\[PRE-PUSH OK\]' "$PUSH_LOG"; then
  echo "error: expected [PRE-PUSH OK] in pre-push output" >&2
  cat "$PUSH_LOG" >&2
  exit 1
fi
if [ "$push_rc" -ne 0 ]; then
  echo "error: push failed with exit $push_rc" >&2
  cat "$PUSH_LOG" >&2
  exit 1
fi

echo "[PASS] real hooks passed: pre-commit (parity + manifest) and pre-push (parity + secret scan + ${TAG} invariants, [PRE-PUSH OK])"
