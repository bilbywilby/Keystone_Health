# Changelog

All notable changes to `com.keystone.health` (Keystone Health Audit) are
recorded here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

This records engineering changes; it is not legal or medical advice.

## [Unreleased]

Work after the `v0.2.1` release tag (which points at `eb0347b`).

### Added

- Multi-platform release pipeline: orchestrator, seven target adapters,
  type-based archive verification, Steam config rendering, and fixture tests
  (`23ec073`, `861ff46`, `4521eb0`).
- Dedicated `v*` tag validation workflow, plus tag/version invariants in
  pre-push and CI (`3f82f63`, `51105ed`).
- `MANIFEST.sha256` verification in the pre-commit hook (`74f4bb4`).
- Privacy and threat model, accessibility checklist, and the pseudonymization
  and salt-lineage specification (`b8829cb`, `e4a0649`, `9a9c18f`).

### Fixed

- Pre-push now refuses to move an already-published remote tag (`a98814f`).

### Tests

- Annotated-tag dereferencing in the release-tag validator (`cbfcd1f`).

## [0.2.1] - 2026-12-14

### Fixed

- NCCI PTP rows with the deletion column omitted no longer read the modifier
  indicator as a deletion date (`eb4d66e`).

### Changed

- `versionCode = 5`, `versionName = "0.2.1"` (`eb0347b`).
