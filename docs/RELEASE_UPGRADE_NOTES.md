# Keystone Health Release Upgrade Notes

## Direct-Patient Bill Auditing

- Exact-cents line inputs remain non-negative and overflow-safe.
- Missing posted-price/state-average evidence remains `MISSING_BENCHMARK`.
- Every benchmark needs provenance: HTTPS source, retrieval date, effective date, and SHA-256 digest.
- Dispute packets are evidence aids, not legal determinations.

## Expressive M3

- Stable test tags cover direct-bill root, add-line, and dispute actions.
- Catalog cards expose heading, contentDescription, stateDescription, and status text.
- Domain logic remains outside Compose; UI maps state only.

## Release Integrity

- Reference fixtures are pinned and symlink-regulated.
- MANIFEST.sha256 is byte-sorted and atomically regenerated.
- Offline bundle restore emits both bundle and receipt digests.
- x86_64 GitHub Actions provide the Compose/Robolectric runtime gate.
