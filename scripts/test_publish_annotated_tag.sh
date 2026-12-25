#!/bin/sh
# Re-exec under bash: /usr/bin/env may be absent (Termux, minimal chroot).
if [ -z "${BASH_VERSION:-}" ]; then exec bash "$0" "$@"; fi
# Scratch-remote harness for publish_annotated_tag.sh.
set -euo pipefail
umask 077

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
target_script="${1:-${script_dir}/publish_annotated_tag.sh}"
[[ -f "$target_script" ]] || {
  printf 'error: target script not found: %s\n' "$target_script" >&2
  exit 2
}

work_dir="$(mktemp -d "${TMPDIR:-/tmp}/tag-harness.XXXXXX")"
cleanup() {
  rm -rf "$work_dir"
}
trap cleanup EXIT

init_fixture() {
  local case_dir="$1"
  mkdir -p "$case_dir/remote.git" "$case_dir/repo"
  git init --bare -q "$case_dir/remote.git"
  git init -q -b main "$case_dir/repo"
  git -C "$case_dir/repo" config user.name "Test Harness"
  git -C "$case_dir/repo" config user.email "harness@example.invalid"
  git -C "$case_dir/repo" config commit.gpgsign false
  git -C "$case_dir/repo" remote add origin "$case_dir/remote.git"

  printf 'one\n' > "$case_dir/repo/file.txt"
  git -C "$case_dir/repo" add file.txt
  git -C "$case_dir/repo" commit -q -m "commit 1"

  printf 'two\n' > "$case_dir/repo/file.txt"
  git -C "$case_dir/repo" add file.txt
  git -C "$case_dir/repo" commit -q -m "commit 2"

  git -C "$case_dir/repo" push -q -u origin main
}

assert_fail() {
  local desc="$1"
  shift
  if "$@" >/dev/null 2>&1; then
    printf 'FAIL (unexpected success): %s\n' "$desc" >&2
    exit 1
  fi
}

# 1. Matching annotated tag on older commit with advanced remote branch tip
c1="$work_dir/case1"
init_fixture "$c1"
base_sha="$(git -C "$c1/repo" rev-parse HEAD~1)"
printf 'three\n' > "$c1/repo/file.txt"
git -C "$c1/repo" add file.txt
git -C "$c1/repo" commit -q -m "commit 3"
git -C "$c1/repo" push -q origin main
git -C "$c1/repo" tag -a -m "release v1.0.0" v1.0.0 "$base_sha"

(cd "$c1/repo" && bash "$target_script" v1.0.0 main origin >/dev/null)
remote_v1="$(git ls-remote --tags "$c1/remote.git" refs/tags/v1.0.0 | awk '{print $1}')"
local_v1="$(git -C "$c1/repo" rev-parse refs/tags/v1.0.0)"
[[ -n "$remote_v1" && "$remote_v1" == "$local_v1" ]]
printf 'PASS: matching annotated tag with advanced branch tip\n'

# 2. Already published matching tag exits cleanly without re-pushing
(cd "$c1/repo" && bash "$target_script" v1.0.0 main origin >/dev/null)
printf 'PASS: idempotent when matching annotated tag is already published\n'

# 3. Rejects lightweight tag
c2="$work_dir/case2"
init_fixture "$c2"
git -C "$c2/repo" tag v0.9.0 HEAD
assert_fail "lightweight tag must be rejected" bash -c "cd \"$c2/repo\" && bash \"$target_script\" v0.9.0 main origin"
[[ -z "$(git ls-remote --tags "$c2/remote.git" refs/tags/v0.9.0)" ]]
printf 'PASS: rejects lightweight tag\n'

# 4. Rejects tag pointing to uncontained commit
c3="$work_dir/case3"
init_fixture "$c3"
git -C "$c3/repo" checkout -q -b side HEAD~1
printf 'side\n' > "$c3/repo/side.txt"
git -C "$c3/repo" add side.txt
git -C "$c3/repo" commit -q -m "side commit"
git -C "$c3/repo" tag -a -m "uncontained v1.1.0" v1.1.0 HEAD
git -C "$c3/repo" checkout -q main

assert_fail "uncontained tag must be rejected" bash -c "cd \"$c3/repo\" && bash \"$target_script\" v1.1.0 main origin"
[[ -z "$(git ls-remote --tags "$c3/remote.git" refs/tags/v1.1.0)" ]]
printf 'PASS: rejects uncontained tag commit\n'

# 5. Rejects divergent remote tag and preserves remote ref
c4="$work_dir/case4"
init_fixture "$c4"
git -C "$c4/repo" tag -a -m "remote v2.0.0" v2.0.0 HEAD
git -C "$c4/repo" push -q origin refs/tags/v2.0.0:refs/tags/v2.0.0
orig_remote_v2="$(git ls-remote --tags "$c4/remote.git" refs/tags/v2.0.0 | awk '{print $1}')"

git -C "$c4/repo" tag -d v2.0.0 >/dev/null
git -C "$c4/repo" tag -a -m "different v2.0.0" v2.0.0 HEAD~1

assert_fail "divergent tag must be rejected" bash -c "cd \"$c4/repo\" && bash \"$target_script\" v2.0.0 main origin"
after_remote_v2="$(git ls-remote --tags "$c4/remote.git" refs/tags/v2.0.0 | awk '{print $1}')"
[[ "$orig_remote_v2" == "$after_remote_v2" ]]
printf 'PASS: rejects divergent remote tag and preserves remote ref\n'

# 6. Rejects when target branch does not exist on remote
c5="$work_dir/case5"
init_fixture "$c5"
git -C "$c5/repo" tag -a -m "release v2.1.0" v2.1.0 HEAD

assert_fail "missing remote branch must be rejected" bash -c "cd \"$c5/repo\" && bash \"$target_script\" v2.1.0 nonexistent-branch origin"
[[ -z "$(git ls-remote --tags "$c5/remote.git" refs/tags/v2.1.0)" ]]
printf 'PASS: rejects missing remote branch and leaves remote tag absent\n'

# 7. Rejects invocation outside a Git repository and succeeds from inside
c6="$work_dir/case6"
outside_dir="$work_dir/outside-non-git"
mkdir -p "$outside_dir"
init_fixture "$c6"
git -C "$c6/repo" tag -a -m "release v2.2.0" v2.2.0 HEAD

assert_fail "invocation outside a git work tree must fail" bash -c "cd \"$outside_dir\" && bash \"$target_script\" v2.2.0 main origin"
[[ -z "$(git ls-remote --tags "$c6/remote.git" refs/tags/v2.2.0)" ]]
[[ -z "$(ls -A "$outside_dir")" ]]

(cd "$c6/repo" && bash "$target_script" v2.2.0 main origin >/dev/null)
remote_v22="$(git ls-remote --tags "$c6/remote.git" refs/tags/v2.2.0 | awk '{print $1}')"
local_v22="$(git -C "$c6/repo" rev-parse refs/tags/v2.2.0)"
[[ -n "$remote_v22" && "$remote_v22" == "$local_v22" ]]
printf 'PASS: rejects out-of-repo invocation and succeeds inside repository\n'

# 8. Published tag stays idempotent after the branch is deleted
c7="$work_dir/case7"
init_fixture "$c7"
git -C "$c7/repo" tag -a -m "release v3.0.0" v3.0.0 HEAD
(cd "$c7/repo" && bash "$target_script" v3.0.0 main origin >/dev/null)
git -C "$c7/repo" push -q origin --delete main
(cd "$c7/repo" && bash "$target_script" v3.0.0 main origin >/dev/null)
printf 'PASS: published tag is idempotent even when the branch is gone\n'

# 9. Rejects non-existent local tag without creating refs
c8="$work_dir/case8"
init_fixture "$c8"
assert_fail "non-existent local tag must be rejected" bash -c "cd \"$c8/repo\" && bash \"$target_script\" v9.9.9 main origin"
[[ -z "$(git ls-remote --tags "$c8/remote.git" refs/tags/v9.9.9)" ]]
[[ -z "$(git -C "$c8/repo" tag -l v9.9.9)" ]]
printf 'PASS: rejects non-existent local tag cleanly\n'

# 10. Succeeds when invoked from a nested subdirectory inside the repository
c9="$work_dir/case9"
init_fixture "$c9"
nested_dir="$c9/repo/nested/sub/package"
mkdir -p "$nested_dir"
git -C "$c9/repo" tag -a -m "release v2.3.0" v2.3.0 HEAD

(cd "$nested_dir" && bash "$target_script" v2.3.0 main origin >/dev/null)
remote_v23="$(git ls-remote --tags "$c9/remote.git" refs/tags/v2.3.0 | awk '{print $1}')"
local_v23="$(git -C "$c9/repo" rev-parse refs/tags/v2.3.0)"
[[ -n "$remote_v23" && "$remote_v23" == "$local_v23" ]]
[[ -z "$(ls -A "$nested_dir")" ]]
printf 'PASS: succeeds when invoked from nested subdirectory\n'

# 11. Supports custom remote names and rejects unconfigured remotes
c10="$work_dir/case10"
init_fixture "$c10"
mkdir -p "$c10/upstream.git"
git init --bare -q "$c10/upstream.git"
git -C "$c10/repo" remote add upstream "$c10/upstream.git"
git -C "$c10/repo" push -q -u upstream main
git -C "$c10/repo" tag -a -m "release v2.4.0" v2.4.0 HEAD

assert_fail "unconfigured remote must be rejected" bash -c "cd \"$c10/repo\" && bash \"$target_script\" v2.4.0 main missing-remote"
[[ -z "$(git ls-remote --tags "$c10/upstream.git" refs/tags/v2.4.0)" ]]
[[ -z "$(git ls-remote --tags "$c10/remote.git" refs/tags/v2.4.0)" ]]

(cd "$c10/repo" && bash "$target_script" v2.4.0 main upstream >/dev/null)
remote_v24_up="$(git ls-remote --tags "$c10/upstream.git" refs/tags/v2.4.0 | awk '{print $1}')"
remote_v24_orig="$(git ls-remote --tags "$c10/remote.git" refs/tags/v2.4.0)"
local_v24="$(git -C "$c10/repo" rev-parse refs/tags/v2.4.0)"
[[ -n "$remote_v24_up" && "$remote_v24_up" == "$local_v24" ]]
[[ -z "$remote_v24_orig" ]]
printf 'PASS: publishes to custom remote and isolates non-target remotes\n'

# 12. Rejects invalid tag names under git check-ref-format
c11="$work_dir/case11"
init_fixture "$c11"
for bad_tag in "v1..0" "v1.0.0/" "v1.0.0~1" "bad tag" "v2.7.0^1" "v2.7.0:colon" "v2.7.0?q" "v2.7.0*star" "v2.7.0[br" 'v2.7.0\backslash' ".v2.7.0" "v2.7.0.lock" "v2.7.0@{0}"; do
  assert_fail "invalid tag name '$bad_tag' must be rejected" bash -c "cd \"$c11/repo\" && bash \"$target_script\" \"$bad_tag\" main origin"
done
[[ -z "$(git ls-remote --tags "$c11/remote.git")" ]]
printf 'PASS: rejects invalid tag names via git check-ref-format\n'

# 13. Rejects invalid branch names under git check-ref-format
c12="$work_dir/case12"
init_fixture "$c12"
git -C "$c12/repo" tag -a -m "release v2.5.0" v2.5.0 HEAD
for bad_branch in "main.lock" "bad..branch" "bad^branch" "release/" "branch~1" "branch:colon" "branch?q" "branch*star" "branch[br" 'branch\backslash' "refs/heads/.hidden" "branch@{0}"; do
  assert_fail "invalid branch name '$bad_branch' must be rejected" bash -c "cd \"$c12/repo\" && bash \"$target_script\" v2.5.0 \"$bad_branch\" origin"
done
[[ -z "$(git ls-remote --tags "$c12/remote.git" refs/tags/v2.5.0)" ]]
printf 'PASS: rejects invalid branch names via git check-ref-format\n'

# 14. Rejects zero arguments and more than three positional arguments
c13="$work_dir/case13"
init_fixture "$c13"
git -C "$c13/repo" tag -a -m "release v2.6.0" v2.6.0 HEAD

assert_fail "zero positional arguments must be rejected" bash -c "cd \"$c13/repo\" && bash \"$target_script\""
assert_fail "four positional arguments must be rejected" bash -c "cd \"$c13/repo\" && bash \"$target_script\" v2.6.0 main origin extra_arg"
[[ -z "$(git ls-remote --tags "$c13/remote.git" refs/tags/v2.6.0)" ]]
printf 'PASS: rejects zero and excess positional arguments\n'

# 15. Rejects empty-string positional arguments for tag, branch, or remote
c14="$work_dir/case14"
init_fixture "$c14"
git -C "$c14/repo" tag -a -m "release v2.7.0" v2.7.0 HEAD

assert_fail "empty tag argument must be rejected" bash -c "cd \"$c14/repo\" && bash \"$target_script\" \"\" main origin"
assert_fail "empty branch argument must be rejected" bash -c "cd \"$c14/repo\" && bash \"$target_script\" v2.7.0 \"\" origin"
assert_fail "empty remote argument must be rejected" bash -c "cd \"$c14/repo\" && bash \"$target_script\" v2.7.0 main \"\""
[[ -z "$(git ls-remote --tags "$c14/remote.git" refs/tags/v2.7.0)" ]]
printf 'PASS: rejects empty-string tag, branch, and remote arguments\n'

# 16. Rejects whitespace-only branch and remote arguments
c15="$work_dir/case15"
init_fixture "$c15"
git -C "$c15/repo" tag -a -m "release v2.8.0" v2.8.0 HEAD
for ws in " " "   " $'\t'; do
  assert_fail "whitespace branch must be rejected" bash -c 'cd "$1" && bash "$2" v2.8.0 "$3" origin' _ "$c15/repo" "$target_script" "$ws"
  assert_fail "whitespace remote must be rejected" bash -c 'cd "$1" && bash "$2" v2.8.0 main "$3"' _ "$c15/repo" "$target_script" "$ws"
done
[[ -z "$(git ls-remote --tags "$c15/remote.git" refs/tags/v2.8.0)" ]]
printf 'PASS: rejects whitespace-only branch and remote arguments\n'

# 17. Local lightweight tag vs annotated remote tag: reject and mutate nothing
c16="$work_dir/case16"
init_fixture "$c16"
git -C "$c16/repo" tag -a -m "remote annotated" v3.1.0 HEAD
git -C "$c16/repo" push -q origin refs/tags/v3.1.0:refs/tags/v3.1.0
git -C "$c16/repo" tag -d v3.1.0 >/dev/null
git -C "$c16/repo" tag v3.1.0 HEAD
local_oid="$(git -C "$c16/repo" rev-parse refs/tags/v3.1.0)"
remote_oid="$(git --git-dir="$c16/remote.git" rev-parse refs/tags/v3.1.0)"
assert_fail "lightweight local vs annotated remote must be rejected" \
  bash -c "cd \"$c16/repo\" && bash \"$target_script\" v3.1.0 main origin"
[[ "$(git -C "$c16/repo" rev-parse refs/tags/v3.1.0)" == "$local_oid" ]]
[[ "$(git --git-dir="$c16/remote.git" rev-parse refs/tags/v3.1.0)" == "$remote_oid" ]]
printf 'PASS: rejects lightweight local vs annotated remote without mutation\n'

# 18. Annotated local tag vs lightweight remote tag: reject and mutate nothing
c17="$work_dir/case17"
init_fixture "$c17"
git -C "$c17/repo" tag v3.2.0 HEAD
git -C "$c17/repo" push -q origin refs/tags/v3.2.0:refs/tags/v3.2.0
git -C "$c17/repo" tag -d v3.2.0 >/dev/null
git -C "$c17/repo" tag -a -m "local annotated" v3.2.0 HEAD
local_oid="$(git -C "$c17/repo" rev-parse refs/tags/v3.2.0)"
remote_oid="$(git --git-dir="$c17/remote.git" rev-parse refs/tags/v3.2.0)"
assert_fail "annotated local vs lightweight remote must be rejected" \
  bash -c "cd \"$c17/repo\" && bash \"$target_script\" v3.2.0 main origin"
[[ "$(git -C "$c17/repo" rev-parse refs/tags/v3.2.0)" == "$local_oid" ]]
[[ "$(git --git-dir="$c17/remote.git" rev-parse refs/tags/v3.2.0)" == "$remote_oid" ]]
printf 'PASS: rejects annotated local vs lightweight remote without mutation\n'

printf 'ALL TAG HARNESS CHECKS PASSED\n'
