# Material 3 add-ons for the Keystone Health audit app

Design catalog and verification register. The Android client is currently
Views/XML (`android/app`); these are targets for a Compose / Material 3
migration. The pure-JVM contract layer for the first ten already lives in the
`keystone-m3` project under `feature/audit`.

## Platform constraints

- `minSdk 26`, `compileSdk`/`targetSdk 35`, zero Android permissions.
- Documents only through SAF (`OpenDocument`, `CreateDocument`, the photo
  picker); no media, camera, calendar or location permissions.
- Notifications need runtime `POST_NOTIFICATIONS` with an in-app fallback;
  alarms stay inexact unless `SCHEDULE_EXACT_ALARM` is granted.
- Biometric unlock uses `USE_BIOMETRIC` (normal permission) with a
  device-credential fallback.

## Verified API register

Corrections from review. Treat any unlisted name as design intent until the
pinned Material 3 version compiles it.

| Claimed | Status |
|---|---|
| `animateShapeAsState` | Not an API -- animate a `Dp` and build `RoundedCornerShape` |
| `HorizontalStepIndicator` | Not a component -- custom Row/stepper |
| `MaterialSymbol` as a composable | Not built in -- `Icons.*` or a font asset |
| `TabDefaults.Indicator` | Not an API -- `TabRowDefaults.SecondaryIndicator` / `PrimaryIndicator` |
| `containerTransform`, `fadeThrough` | Not Compose primitives -- `SharedTransitionLayout` (experimental); `fadeIn`/`fadeOut` |
| `SearchView` | Not a Compose component -- `SearchBar` (its API changed across M3 releases) |
| `rememberSharedElementState` | Not an API -- `SharedTransitionLayout` + `sharedElement` |
| `NavigationSuiteScaffold` | Real (`material3-adaptive`) |

## The ten core add-ons

1. **Adaptive audit shell** -- `NavigationSuiteScaffold` plus list-detail panes; bar on phones, rail on tablets.
2. **Carrier/region workspaces** -- seed-based themes and `SegmentedButton`; `approvedPct` stays signed (a rate decrease is legitimate).
3. **EOB and denial intake** -- SAF picker, on-device OCR, confidence-flagged correction grid.
4. **Allowed-amount variance cards** -- clamped progress indicator, true signed percentage in text, exact `Decimal` detail.
5. **Statutory deadline studio** -- deadlines from the versioned rules file with source chips and `verified` state; `.ics` export instead of calendar access.
6. **Provider network triage** -- in-network all services / non-emergency only / out-of-network emergency-only badges with text labels.
7. **County coverage and DHS surface** -- 67-county grid with versioned contact data, never color-only.
8. **Consent matrix and redaction preview** -- policy-backed presets, no "minimal publish", live public-view diff.
9. **Salt-lineage and build-provenance sheet** -- `salt_id` and digest prefixes only; label the readout as evidence, not proof.
10. **Low-glare accessible research explorer** -- dark-theme override, 200% font scale, TalkBack semantics, charts with n, confidence intervals and a methods sheet.

## Keystone-specific extensions (11-20)

11 East/West region toggle · 12 three-lane grievance / external review / fair hearing
planner · 13 county eligibility grid · 14 CHIP vs. adult Medicaid · 15 formulary
tiers · 16 PA DHS coordination surface · 17 behavioral-health pathway · 18
emergency vs. non-emergency network badges · 19 masked dual-identity header ·
20 fair-hearing outcome cards.

## Pure-JVM contract layer (`keystone-m3`)

`RatingAreaComparison`, `AllowedVariance` (+ `varianceDefined`), `OopInputs`,
`LedgerStepState`, `ClaimFilter`, `AppealChecklist` (bounded undo),
`PseudonymLineage`, `BuildProvenance`, `RuleReference`, `AdaptivePaneState`,
plus `CanonicalJson` / `LedgerChainVerifier` in `feature/ledger`. All are covered
by the executable harnesses under `scripts/verify_all.sh` in that project.

## Data and legal rules

- One signed rule pack; entries stay `verified = false` until a source URL,
  quote and effective date are recorded.
- Deadlines are counted from the date printed on the notice and remain
  unverified until counsel confirms them.
- Ownership-graph edges need a primary source, retrieval date, status and a
  correction path.

## Accessibility

See `docs/ACCESSIBILITY_CHECKLIST.md`. Every status pairs shape, icon and text;
targets are at least 48dp; text scales to 200% without clipping.

## Related documents

`docs/PRIVACY_THREAT_MODEL.md`, `docs/PSEUDONYMIZATION.md`,
`docs/github-release-architecture.md`, `HANDOVER.json`.
