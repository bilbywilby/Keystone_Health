# ADR-0014: Storage and Integrity Policy for `folded_sources/`

- **Status:** Proposed (pending maintainer decision)
- **Date:** 2026-12-28
- **Scope:** `bilbywilby/keystone` and folded snapshots (e.g. `folded_sources/Keystone_Health/`)
- **Related controls:** `MANIFEST.sha256`, `scripts/check_fold_drift_defaults.sh`, `scripts/verify_bundle_manifest.py`, `scripts/verify_repo_health.sh`, `.github/workflows/health-check.yml`

## Context

`folded_sources/` contains upstream snapshots used for local/CI verification. Keeping large snapshots directly in Git improves offline reproducibility but increases clone/pack size and drift risk.

## Decision drivers

- Zero-dependency offline verification (stdlib/POSIX + SHA-256 manifests).
- Fail-closed drift detection before merge.
- Predictable clone/CI cost on constrained devices (Termux/ARM64).
- No destructive history rewrite without verified backups.

## Options

| Option | Pros | Cons |
|---|---|---|
| Tracked snapshot (current) | Works offline after clone; simple verification | Repo/pack growth; mobile/CI checkout cost |
| Git LFS | Smaller Git history for large blobs | External quota/endpoint dependency; weaker air-gapped story |
| Git submodules | Pins upstream commits | Extra checkout/auth complexity; breaks single-tree snapshot assumptions |
| Release bundle + `.sha256` sidecar | Small Git footprint; immutable artifact | Requires fetch/unpack step; needs retention/mirror |

## Recommended policy (proposed)

1. **Short term:** keep small, gate-critical folded fixtures tracked and manifest-verified.
2. **Steady state:** move large historical/upstream snapshots to versioned release bundles (`.tar.zst` or `git bundle`) with `.sha256` sidecars and recorded metadata.
3. **Do not adopt as primary:** Git LFS or unmirrored submodules for bulk folded archives.

## Guardrails

- Do **not** prune `folded_sources/` history until a verified bundle + `.sha256` backup exists on secondary storage.
- Keep `scripts/check_fold_drift_defaults.sh` wired into health/run-all checks; add SHA-pinned CI drift workflow when action SHAs are selected.
- Verify extracted bundles with `scripts/verify_bundle_manifest.py`.
- Treat manifest-scope changes as intentional (refresh manifests only with deliberate snapshot updates).

## Consequences

- Positive: bounded repo growth, preserved offline SHA-256 verification, deterministic gates.
- Negative: bundle fetch/cache step for full historical snapshots.
- Follow-up: measure `folded_sources/` size/churn; define promotion thresholds; add pinned fold-drift CI workflow.
