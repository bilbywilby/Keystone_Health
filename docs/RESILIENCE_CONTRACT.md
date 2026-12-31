# Keystone Health — Resilience & Reusability Contract

## Purpose

This document defines the minimum integrity, validation, and accessibility behavior required of every audit feature before it is merged.

## 1. Reference Data Integrity

The following fixtures must exist under `data/reference/`:

- `pa_rating_areas_and_counties.json`
- `mpfs_2026_common_cpt_benchmarks.json`
- `gpci_by_rating_area.json`
- `fpl_2026_guidelines.json`
- `rating_areas_2026.json`
- `rating_areas_2027.json`
- `rating_area_drift_2026_2027_allowlist.json`
- `carc_rarc_reference.json`
- `pa_regulatory_resources.json`

Run:

```bash
python3 scripts/reference_integrity_check.py
```

The validator fails closed unless:

- RA1 through RA9 are exactly present
- all 67 unique Pennsylvania counties are mapped
- MPFS has at least one CPT/HCPCS code row
- CARC/RARC and regulatory fixtures are valid, non-empty objects

## 2. Identifier Validation

Use `AuditValidators` before constructing audit queries:

- CPT/HCPCS: exactly five letters/digits
- NPI: exactly ten digits
- Pennsylvania county FIPS: five digits beginning with `42`
- Amounts: non-negative cents

## 3. Export Manifest Integrity

`ExportManifestBuilder` must:

- reject SHA-256 values that are not exactly 64 hexadecimal characters
- reject absolute or directory-traversal paths
- sort entries deterministically by path
- lowercase normalized digests
- parse only valid manifest rows

## 4. Manifest & Release Gate

Every release must pass:

```bash
python3 scripts/reference_integrity_check.py
python3 -m pytest tests/ --tb=short -q
python3 -m pytest pa_audit/tests/test_audit.py -v
LC_ALL=C sort -c -k2 MANIFEST.sha256
python3 scripts/verify_manifest.py
```

## 5. Compose & TalkBack Contract

Every interactive add-on must:

- use a 48.dp minimum target size
- expose dynamic status through `stateDescription`
- expose action labels through `contentDescription`
- mark pane and section titles with `heading()`
- announce async completion/failure through a polite live region
- keep toggle and date-edit actions in separate semantic nodes

## 6. Robolectric CI Contract

Compose and Robolectric tests run on `ubuntu-latest` (x86_64), not the Android ARM64 Termux host.

The workflow `.github/workflows/android-robolectric.yml` must:

- use a pinned JDK 17 setup
- compile main and test Kotlin sources
- run `:app:testDebugUnitTest --continue`
- upload JUnit XML artifacts even on failure
- verify MANIFEST ordering and digest bytes before Gradle execution

## 7. Offline Robolectric Seed Contract

Robolectric artifacts may be prepared from an existing Gradle cache or supplied as a verified Maven-layout seed.

```bash
sh scripts/extract_offline_robolectric.sh \
  "${HOME}/.gradle/caches/modules-2" \
  "${HOME}/offline-artifacts/robolectric"

ALLOW_NETWORK=0 sh scripts/seed_offline_robolectric.sh \
  "${HOME}/src/Keystone_Health" \
  "${HOME}/offline-artifacts/robolectric" \
  "${HOME}/.gradle-offline-keystone"
```

The seed scripts must reject symlinks, unsafe paths, missing POM/MANIFEST entries, checksum drift, missing Robolectric artifacts, and network-enabled Gradle resolution.

## 8. Failure Behavior

Features must separate these states instead of silently passing:

- `PASS`
- `FAIL`
- `MISSING_EVIDENCE`
- `NOT_APPLICABLE`
- `STALE_CACHE`
- `UNVERIFIED_MANIFEST`

No export should complete while any required payload has an unverified digest.
