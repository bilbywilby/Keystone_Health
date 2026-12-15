# Compose Migration Plan (Keystone Health)

**Status:** proposal (grounded in `docs/architecture-baseline.md`)  
**Goal:** introduce Jetpack Compose + Material 3 incrementally without breaking the existing zero-permission Views/XML app.

## Guiding constraints
- Preserve `com.keystone.health` app identity, zero-permission manifest, SAF-based I/O, and `allowBackup=false`.
- Do not replace existing Gradle/Activities/security behavior wholesale.
- Do not ship placeholder/TODO UI as production.
- Keep Python `src/` rule logic authoritative; Kotlin on-device checks must be labeled/contracted.

## Phase 0 — Baseline & decision gates (required)
- [ ] Confirm build green in CI for current Views app (`android-compile.yml` / local Gradle env).
- [ ] Record architecture baseline (done).
- [ ] Decide Python strategy:
  - **A. Chaquopy** (bundle Python engine on-device) — highest parity, heavier build/deps.
  - **B. JSON contract** (Kotlin app imports/exports JSON; Python CLI runs off-device/CI) — simplest, offline-on-device but not full in-app audit.
  - **C. Kotlin port of selected rules** — mobile-native, highest drift risk; requires golden test vectors shared with Python.
- [ ] Decide module strategy: start with feature packages inside `:app`; extract Gradle modules only after interfaces stabilize.

## Phase 1 — Compose foundation (no behavior change)
1. Add version-catalog or explicit Compose BOM deps compatible with AGP 8.7.3 / Kotlin 2.0.21.
2. Enable Compose build features; add `activity-compose`, Material3, navigation-compose, lifecycle-viewmodel-compose.
3. Create `core/designsystem/theme/` (Color/Type/Theme) + minimal reusable components.
4. Add a new `ComposeMainActivity` (or migrate `MainActivity` behind a feature flag) that renders a simple M3 shell.
5. Keep existing `MainActivity`/`PacketViewerActivity` XML flows reachable until parity is confirmed.
6. Add basic instrumented/screenshot-free UI smoke test (launch + nav).

**Exit criteria:** app builds, existing tests pass, existing SAF import/export/packet export still works.

## Phase 2 — Migrate existing flows into Compose
Migrate in order of risk/value:
1. **Trust/Integrity surface** (existing self-check digest + app/version/source status) — read-only.
2. **Local checks** (GFE/ingestion checks) — preserve exact outputs; back by shared test vectors.
3. **Ledger import/export** (SAF) — preserve ScrubbedLedgerCodec/SAF behavior.
4. **Packet viewer/export** — preserve packet JSON schema fields (`packet_type`, `schema_version`, etc.).

**Exit criteria:** feature parity with current Views app; no new permissions; no PII leakage.

## Phase 3 — Evidence Vault foundation
- Add local metadata store (Room or file-backed index; decision required) for evidence records.
- Store original files via SAF references/private copies per security decision; record SHA-256, mime, size, createdAt.
- Link evidence to claim/case/audit run IDs.
- Align with existing `schema/evidence_record.schema.json` and `tools/tsa_verify.py` (do not invent parallel schema).

## Phase 4 — Dashboard + case workflow
- Dashboard reads local audit result/ledger indexes (not hardcoded).
- Case/timeline model with explicit rule-source/version for deadlines.
- All displayed findings cite rule/source/version and evidence.

## Phase 5+ — Scanner / Law Explorer / Letters / Plans / Resources / Copilot
Only after Phases 1–4 are stable:
- Scanner: import/capture + review-first OCR; no auto-submit uncertain fields.
- Law explorer: local versioned source snapshots with citation/effective/retrieved dates.
- Letters: editable drafts from templates; no auto-send.
- Copilot: local-first, source-grounded, explicit consent for any external processing; disabled by default.

## What not to do
- Do not move `android/ui-scaffold/` into build without fixing TODOs/imports/deps.
- Do not add network permission for “future” features.
- Do not log PHI/payloads in exceptions.
- Do not claim legal determinations from heuristic checks.
