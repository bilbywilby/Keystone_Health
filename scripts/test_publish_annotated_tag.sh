#!/usr/bin/env bash
# Scratch-remote harness for publish_annotated_tag.sh.
set -euo pipefail
umask 077

SCRIPT="${1:-$(cd "$(dirname "$0")" && pwd)/publish_annotated_tag.sh}"

WORK="$(mktemp -d "${TMPDIR:-/tmp}/tag-harness.XXXXXX")"
chmod 0700 "$WORK"
trap 'rm -rf "$WORK"' EXIT

git init --bare -q "$WORK/remote.git"
git init -q -b main "$WORK/repo"
git -C "$WORK/repo" config user.name "Test Runner"
git -C "$WORK/repo" config user.email "test@example.invalid"
git -C "$WORK/repo" remote add origin "$WORK/remote.git"

printf 'init\n' > "$WORK/repo/file.txt"
git -C "$WORK/repo" add file.txt
git -C "$WORK/repo" commit -q -m "c1"
printf 'second\n' > "$WORK/repo/file.txt"
git -C "$WORK/repo" commit -q -am "c2"
git -C "$WORK/repo" push -q -u origin main

# The script inspects the current repository, so run from the scratch repo.
cd "$WORK/repo"

# Case 1: publish, advance the branch, re-run (must be idempotent)
git tag -a v0.2.1 -m "release v0.2.1"
bash "$SCRIPT" v0.2.1 main
printf 'third\n' > file.txt
git commit -q -am "c3"
git push -q origin main
bash "$SCRIPT" v0.2.1 main
echo "PASS: matching annotated tag with advanced branch tip"

# Case 2: new tag whose commit is not contained in the remote branch
git checkout -q -b side HEAD~1
printf 'side\n' > side.txt
git add side.txt
git commit -q -m "side commit"
git tag -a v0.2.2 -m "off-branch tag"
if bash "$SCRIPT" v0.2.2 main 2>/dev/null; then
  echo "FAIL: expected non-zero exit when tag commit is not on main" >&2
  exit 1
fi
echo "PASS: rejects uncontained tag commit"

# Case 3: divergent remote tag object must be rejected without overwriting
git checkout -q main
before="$(git --git-dir="$WORK/remote.git" rev-parse refs/tags/v0.2.1)"
git tag -f -a v0.2.1 -m "different tag object" HEAD~1 >/dev/null
if bash "$SCRIPT" v0.2.1 main 2>/dev/null; then
  echo "FAIL: expected non-zero exit on divergent remote tag" >&2
  exit 1
fi
after="$(git --git-dir="$WORK/remote.git" rev-parse refs/tags/v0.2.1)"
[ "$before" = "$after" ]
echo "PASS: rejects divergent remote tag and preserves remote ref"

echo "ALL TAG HARNESS CHECKS PASSED"
