#!/bin/sh
# Re-exec under bash: /usr/bin/env may be absent (Termux, minimal chroot).
if [ -z "${BASH_VERSION:-}" ]; then exec bash "$0" "$@"; fi
set -euo pipefail
umask 077

usage() {
  printf 'Usage: %s <tag> <branch> [remote]\n' "${0##*/}" >&2
  exit 2
}

case "${1-}" in
  -h | --help)
    printf 'Usage: %s <tag> <branch> [remote]\n' "${0##*/}"
    exit 0
    ;;
esac

[[ $# -ge 2 && $# -le 3 ]] || usage

tag="$1"
branch="$2"
remote="${3-origin}"

[[ -n "$tag" && -n "$branch" && -n "$remote" ]] || usage

case "$branch" in
  *[[:space:]]*)
    printf 'error: branch name must not contain whitespace: %q\n' "$branch" >&2
    exit 2
    ;;
esac
case "$remote" in
  *[[:space:]]*)
    printf 'error: remote name must not contain whitespace: %q\n' "$remote" >&2
    exit 2
    ;;
esac

git check-ref-format "refs/tags/${tag}" >/dev/null 2>&1 || {
  printf 'error: invalid tag name: %s\n' "$tag" >&2
  exit 2
}
git check-ref-format "refs/heads/${branch}" >/dev/null 2>&1 || {
  printf 'error: invalid branch name: %s\n' "$branch" >&2
  exit 2
}

repo_root="$(git rev-parse --show-toplevel 2>/dev/null)" || {
  printf 'error: not inside a git work tree\n' >&2
  exit 1
}
cd "$repo_root"

git remote get-url "$remote" >/dev/null 2>&1 || {
  printf 'error: remote not configured: %s\n' "$remote" >&2
  exit 1
}

local_tag_ref="refs/tags/${tag}"
obj_type="$(git for-each-ref --format='%(objecttype)' "$local_tag_ref" 2>/dev/null || true)"
if [[ -z "$obj_type" ]]; then
  printf 'error: local tag does not exist: %s\n' "$local_tag_ref" >&2
  exit 1
fi
if [[ "$obj_type" != "tag" ]]; then
  printf 'error: %s is not a valid annotated tag object (got %s)\n' "$local_tag_ref" "$obj_type" >&2
  exit 1
fi

local_tag_oid="$(git rev-parse --verify "${local_tag_ref}^{tag}" 2>/dev/null)" || {
  printf 'error: failed to resolve tag object for %s\n' "$local_tag_ref" >&2
  exit 1
}
tagged_commit="$(git rev-parse --verify "${local_tag_ref}^{commit}" 2>/dev/null)" || {
  printf 'error: tag %s does not point to a valid commit\n' "$local_tag_ref" >&2
  exit 1
}

# 1. A published tag is authoritative: if the exact tag object is already on
#    the remote, exit 0 before looking at the branch (which may since be gone).
remote_tag_ref="refs/tags/${tag}"
remote_tag_oid=""
while IFS=$'\t' read -r sha ref; do
  if [[ "$ref" == "$remote_tag_ref" ]]; then
    remote_tag_oid="$sha"
    break
  fi
done < <(git ls-remote --tags "$remote" "$remote_tag_ref")

if [[ -n "$remote_tag_oid" ]]; then
  if [[ "$remote_tag_oid" == "$local_tag_oid" ]]; then
    printf 'ok: tag %s (%s) already published on %s\n' "$tag" "$local_tag_oid" "$remote"
    exit 0
  fi
  printf 'error: remote tag %s diverges: remote points to %s, local tag object is %s\n' "$remote_tag_ref" "$remote_tag_oid" "$local_tag_oid" >&2
  exit 1
fi

# 2. New tag: require containment in the real remote branch tip, fetched first.
remote_branch_ref="refs/heads/${branch}"
remote_tip=""
while IFS=$'\t' read -r sha ref; do
  if [[ "$ref" == "$remote_branch_ref" ]]; then
    remote_tip="$sha"
    break
  fi
done < <(git ls-remote --heads "$remote" "$remote_branch_ref")

if [[ -z "$remote_tip" ]]; then
  printf 'error: remote branch %s not found on %s\n' "$remote_branch_ref" "$remote" >&2
  exit 1
fi

git fetch --no-tags "$remote" "+${remote_branch_ref}:refs/remotes/${remote}/${branch}" >/dev/null 2>&1 || {
  printf 'error: failed to fetch %s from %s\n' "$remote_branch_ref" "$remote" >&2
  exit 1
}

fetched_tip="$(git rev-parse --verify "refs/remotes/${remote}/${branch}" 2>/dev/null)" || {
  printf 'error: missing fetched tip for %s/%s\n' "$remote" "$branch" >&2
  exit 1
}

if [[ "$fetched_tip" != "$remote_tip" ]]; then
  printf 'error: fetched tip %s does not match ls-remote tip %s\n' "$fetched_tip" "$remote_tip" >&2
  exit 1
fi

if ! git merge-base --is-ancestor "$tagged_commit" "$fetched_tip"; then
  printf 'error: tagged commit %s is not an ancestor of %s/%s (%s)\n' "$tagged_commit" "$remote" "$branch" "$fetched_tip" >&2
  exit 1
fi

git push "$remote" "${local_tag_ref}:${remote_tag_ref}"

verified_oid=""
while IFS=$'\t' read -r sha ref; do
  if [[ "$ref" == "$remote_tag_ref" ]]; then
    verified_oid="$sha"
    break
  fi
done < <(git ls-remote --tags "$remote" "$remote_tag_ref")

if [[ "$verified_oid" != "$local_tag_oid" ]]; then
  printf 'error: post-push verification failed for %s on %s\n' "$remote_tag_ref" "$remote" >&2
  exit 1
fi

printf 'published: %s (%s -> %s) on %s\n' "$tag" "$local_tag_oid" "$tagged_commit" "$remote"
