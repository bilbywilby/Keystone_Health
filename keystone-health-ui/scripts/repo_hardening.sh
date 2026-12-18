#!/usr/bin/env bash
# Audit (and optionally apply) repository hardening: POSIX modes, symlink
# guards and Git client hardening.
#
# Usage: repo_hardening.sh audit [--dir PATH]
#        repo_hardening.sh apply [--dir PATH]
set -euo pipefail
umask 077

CMD=${1:-audit}
shift || true
DIR=$PWD
while [ "$#" -gt 0 ]; do
    case "$1" in
        --dir) DIR=$2; shift 2 ;;
        *) echo "unknown option: $1" >&2; exit 1 ;;
    esac
done
[ -d "$DIR/.git" ] || { echo "ERROR: not a git repository: $DIR" >&2; exit 1; }
cd "$DIR"

GIT_HARDENING_KEYS=(
    "transfer.fsckObjects=true"
    "fetch.fsckObjects=true"
    "receive.fsckObjects=true"
    "fsck.objects=true"
    "safe.bareRepository=explicit"
    "core.symlinks=true"
)

audit() {
    local issues=0
    echo "== umask =="
    echo "current umask: $(umask)"

    echo "== permissions (tracked files) =="
    while IFS= read -r -d '' rel; do
        local mode
        mode=$(stat -c '%a' -- "$rel" 2>/dev/null || echo "?")
        case "$mode" in
            600|700) ;;
            *) echo "  WARN $mode  $rel"; issues=$((issues + 1)) ;;
        esac
    done < <(git ls-files -z)
    echo "  non-0600/0700 tracked files: $issues"

    echo "== symlinks =="
    local links
    links=$(find . -type l -not -path './.git/*' | wc -l)
    echo "  symlinks in tree: $links"

    echo "== git hardening =="
    for kv in "${GIT_HARDENING_KEYS[@]}"; do
        local key=${kv%%=*} want=${kv#*=} got
        got=$(git config --get "$key" || true)
        if [ "$got" = "$want" ]; then
            echo "  OK   $key=$got"
        else
            echo "  MISS $key (want $want, got '${got:-unset}')"
            issues=$((issues + 1))
        fi
    done

    echo "== manifest =="
    if python3 scripts/manifest_tool.py check; then :; else issues=$((issues + 1)); fi

    echo "audit issues: $issues"
    [ "$issues" -eq 0 ]
}

apply() {
    for kv in "${GIT_HARDENING_KEYS[@]}"; do
        git config "${kv%%=*}" "${kv#*=}"
    done
    echo "applied git hardening to $(git rev-parse --show-toplevel)"
    audit
}

case "$CMD" in
    audit) audit ;;
    apply) apply ;;
    *) echo "usage: $0 [audit|apply] [--dir PATH]" >&2; exit 1 ;;
esac
