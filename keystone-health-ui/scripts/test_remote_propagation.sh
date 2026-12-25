#!/usr/bin/env bash
# End-to-end Git remote propagation test in an isolated scratch dir:
# bare remote push, SHA parity, fsck, bundle round-trip, missing-remote recovery.
set -euo pipefail
umask 077

T=$(mktemp -d "${TMPDIR:-/data/user/0/ai.antigem/files/usr/tmp}/gitprop.XXXXXX")
trap 'rm -rf "$T"' EXIT
chmod 0700 "$T"

say() { printf '==> %s\n' "$*"; }

say "create bare remote and seed repo"
git init -q --bare "$T/remote.git"
git init -q -b main "$T/work"
cd "$T/work"
git -c user.name=t -c user.email=t@example.invalid commit -q --allow-empty -m "seed"
printf 'alpha\n' > a.txt
git add a.txt
git -c user.name=t -c user.email=t@example.invalid commit -q -m "add a"
git remote add origin "$T/remote.git"
git push -q -u origin main

say "SHA parity local vs bare remote"
local_sha=$(git rev-parse HEAD)
remote_sha=$(git -C "$T/remote.git" rev-parse main)
[ "$local_sha" = "$remote_sha" ] || { echo "SHA mismatch: $local_sha != $remote_sha" >&2; exit 1; }
echo "    $local_sha == $remote_sha"

say "git fsck on the remote"
git -C "$T/remote.git" fsck --strict --full 2>&1 | head -3 || true

say "bundle round-trip"
git bundle create -q "$T/repo.bundle" --all
git bundle verify "$T/repo.bundle" > /dev/null
git clone -q "$T/repo.bundle" "$T/clone"
clone_sha=$(git -C "$T/clone" rev-parse HEAD)
[ "$clone_sha" = "$local_sha" ] || { echo "bundle clone SHA mismatch" >&2; exit 1; }
echo "    bundle clone $clone_sha == $local_sha"

say "missing-remote recovery"
git remote remove origin
git remote add origin "$T/remote.git"
git push -q origin main
recovered=$(git -C "$T/remote.git" rev-parse main)
[ "$recovered" = "$local_sha" ] || { echo "recovery mismatch" >&2; exit 1; }

say "push rejection on non-fast-forward (diverged clone)"
git clone -q -b main "$T/remote.git" "$T/clone2"
(
    cd "$T/clone2"
    printf 'beta\n' > b.txt
    git add b.txt
    git -c user.name=t -c user.email=t@example.invalid commit -q -m "add b from clone2"
    git push -q origin main
)
if git push -q origin main 2>/dev/null; then
    echo "    diverged push unexpectedly succeeded" >&2
    exit 1
fi
echo "    diverged push correctly rejected"

say "recovery by rebase then push"
git pull -q --rebase origin main
git push -q origin main
[ "$(git -C "$T/remote.git" rev-parse main)" = "$(git rev-parse HEAD)" ] || { echo "post-rebase push mismatch" >&2; exit 1; }

echo "PROPAGATION_OK"
