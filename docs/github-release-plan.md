# GitHub Release / Milestone Plan (Repo-grounded)

## Current repo reality
- Active app: small zero-permission Android (`com.keystone.health`) + Python audit engine (`src/`).
- Existing CI includes Android compile workflow and Python-oriented checks/workflows.
- No Compose/Room/Chaquopy/scanner/copilot features are implemented yet.
- `v0.9.0-beta1` may be referenced historically; do not assume it matches current branch state. Verify tags/commits before release claims.

## Milestones (gated)

### M0 — Baseline (now)
- [x] Architecture baseline doc.
- [ ] Confirm current Android CI green on branch.
- [ ] Confirm Python test suite green on branch.
- [ ] Record authoritative package/ID/manifest/security boundaries.
- [ ] Decide Python strategy (Chaquopy vs JSON interchange vs Kotlin port).

**Gate:** no feature work merged without baseline alignment.

### M1 — Compose foundation
- Add Compose/M3 deps + theme + nav shell.
- Keep existing Views flows working.
- Smoke test + build passes.

**Gate:** zero-permission preserved; existing SAF/packet flows still pass.

### M2 — Core workflow parity + Evidence Vault
- Migrate existing local checks/ledger/packet UI to Compose.
- Evidence metadata index + SHA-256 + SAF linkage.
- Shared test vectors for GFE/ingestion parity.

**Gate:** reproducible local checks; no PHI/log regressions.

### M3 — Dashboard + Dispute Timeline + Law Explorer + Letters
- Dashboard from real local data.
- Timeline with rule/versioned deadlines.
- Law/citation browser from versioned local snapshots.
- Editable letter drafts (no auto-send).

**Gate:** every finding/deadline shows source/version/evidence.

### M4 — Plan Comparison + Resources
- Local versioned datasets, county/plan-year filters.
- Resource directory with verified source/retrieval metadata.

**Gate:** no stale-data ambiguity; source dates visible.

### M5 — Copilot + Trust Center
- Source-grounded copilot, local-first, consent-gated external calls.
- Trust center: version/manifest/rule/source freshness (no secrets/PHI).

**Gate:** citation validation + privacy review.

### M6 — Hardening / Beta
- Accessibility pass, offline tests, security review.
- Reproducible build checks, manifest verification, dependency/secret scans.
- Signed release artifacts in protected environment.

## Suggested issue labels
`arch`, `android`, `compose`, `security`, `privacy`, `audit-engine`, `python-bridge`, `evidence`, `scanner`, `timeline`, `law`, `letters`, `plans`, `resources`, `copilot`, `trust`, `ci`, `tests`, `docs`, `release-blocker`.

## PR rules
- Small, reviewable PRs per milestone slice.
- No unrelated security/manifest/Gradle rewrites.
- Include tests or golden vectors for rule/UI behavior changes.
- CI green before merge; release-blockers resolved before tag.
