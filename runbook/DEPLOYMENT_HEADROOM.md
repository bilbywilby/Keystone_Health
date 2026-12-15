# Deployment storage headroom

The 7-stage `termux_deploy.sh` flow does more than write a few large files: it
stages into the four data-pond zones (`data/intake`, `data/sanitized`,
`data/audit`, `data/export`), shells out to `claims_registry_exporter` with
`data/scratch` as working space, runs `unittest discover` (which builds a
temporary tree per test), and produces `claims_registry.csv` / `.xlsx`. That
spends **inodes faster than blocks**, and inode exhaustion is what this device
has historically hit.

## Preflight

```bash
df -h /data/user/0
df -i /data/user/0
du -sh "$TMPDIR" "$HOME/.gradle" "$HOME/.cache" 2>/dev/null
```

## Rule of thumb

- Require roughly **20% headroom on both axes** before a full deploy.
- Below ~50k free inodes, expect `tempfile.mkstemp`, pytest/unittest temp trees
  and manifest regeneration to fail with ENOSPC before `df -h` looks alarming.
- Recovery favors deleting **many small files** (package caches, pip caches,
  Gradle caches, scratch trees), not a few large PDFs.

## Observed state

On 2026-12-15 the device was at ~99% bytes / ~99% inodes. Removing this
session's scratch trees, `pkg clean`, `pip cache purge` and `~/.gradle/caches`
moved it to 1.4G free / ~374k free inodes. Still tight, so treat a deploy as
needing the preflight above.

## If headroom is short

1. Clear caches: `pkg clean`, `pip cache purge`, `rm -rf ~/.gradle/caches`.
2. Remove your own scratch directories under `$TMPDIR` -- not another
   session's (`dsh-workspace-changes-*` and similar belong to their owner).
3. For a smoke test only, skip the pond stages if your deploy script supports
   it; the full 7-stage flow assumes the pond on-device.
