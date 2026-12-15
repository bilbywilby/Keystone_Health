#!/usr/bin/env bash
set -euo pipefail
umask 077

usage() {
  cat <<'EOF'
Usage: publish_annotated_tag.sh <tag_name> <branch_name> [remote_name]

Publishes a local annotated tag to <remote_name> (default: origin) while
checking existing remote tag objects before enforcing branch-tip containment.
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ "$#" -lt 2 || "$#" -gt 3 ]]; then
  usage >&2
  exit 2
fi

tag_name="$1"
branch_name="$2"
remote_name="${3:-origin}"

git rev-parse --is-inside-work-tree >/dev/null 2>&1

local_tag_ref="refs/tags/${tag_name}"
local_branch_ref="refs/heads/${branch_name}"

local_tag_obj="$(git rev-parse -q --verify "${local_tag_ref}^{tag}")" || {
  echo "error: local ref '${local_tag_ref}' is not a valid annotated tag object" >&2
  exit 1
}

local_peeled_commit="$(git rev-parse -q --verify "${local_tag_ref}^{commit}")" || {
  echo "error: local tag '${tag_name}' does not peel to a commit" >&2
  exit 1
}

remote_tag_obj=""
remote_peeled_obj=""
remote_branch_tip=""

while read -r sha ref; do
  [[ -n "${sha:-}" && -n "${ref:-}" ]] || continue
  if [[ "${ref}" == "${local_tag_ref}" ]]; then
    remote_tag_obj="${sha}"
  elif [[ "${ref}" == "${local_tag_ref}^{}" ]]; then
    remote_peeled_obj="${sha}"
  elif [[ "${ref}" == "${local_branch_ref}" ]]; then
    remote_branch_tip="${sha}"
  fi
done <<EOF
$(git ls-remote "${remote_name}" "${local_tag_ref}" "${local_tag_ref}^{}" "${local_branch_ref}")
EOF

if [[ -n "${remote_tag_obj}" ]]; then
  if [[ "${remote_tag_obj}" == "${local_tag_obj}" ]]; then
    exit 0
  fi
  echo "error: remote tag '${local_tag_ref}' diverges (local=${local_tag_obj}, remote=${remote_tag_obj})" >&2
  exit 1
fi

if [[ -n "${remote_peeled_obj}" ]]; then
  echo "error: remote ref '${local_tag_ref}' has peeled object '${remote_peeled_obj}' without matching tag object" >&2
  exit 1
fi

if [[ -z "${remote_branch_tip}" ]]; then
  echo "error: remote branch '${local_branch_ref}' not found on '${remote_name}'" >&2
  exit 1
fi

if ! git merge-base --is-ancestor "${local_peeled_commit}" "${remote_branch_tip}"; then
  echo "error: peeled tag commit '${local_peeled_commit}' is not an ancestor of '${remote_name}/${branch_name}' ('${remote_branch_tip}')" >&2
  exit 1
fi

git push "${remote_name}" "${local_tag_ref}"

confirmed_tag_obj=""
while read -r sha ref; do
  if [[ "${ref}" == "${local_tag_ref}" ]]; then
    confirmed_tag_obj="${sha}"
    break
  fi
done <<EOF
$(git ls-remote "${remote_name}" "${local_tag_ref}")
EOF

if [[ "${confirmed_tag_obj}" != "${local_tag_obj}" ]]; then
  echo "error: post-push verification failed for '${local_tag_ref}'" >&2
  exit 1
fi
