# Module / Package Dependency Map (Proposed, repo-grounded)

## Current state (actual)

```text
android/app (single Gradle module, com.keystone.health)
├── MainActivity.kt  -> GfeThreshold, IngestionChecks, SafLedgerStore, ScrubbedLedgerEntry, LocalDigest
├── PacketViewerActivity.kt
├── GfeThreshold.kt
├── IngestionChecks.kt
├── LedgerImport.kt
├── LedgerSession.kt
├── LocalDigest.kt
└── ledger/
    ├── SafLedgerStore.kt -> ScrubbedLedgerCodec
    └── ScrubbedLedgerCodec.kt

Top-level Python (separate runtime, not bundled into Android)
src/  -> audit engine, CARC, rules, ledger, dispute packet export, CLI
tests/ -> Python tests
schema/ references/ templates/ tools/ docs/
```

## Target package map (inside `:app` first)

```text
org.keystonehealth.vault?  NO — keep com.keystone.health

com.keystone.health
├── app/                     (Application/entry wiring only)
├── core/
│   ├── common/              (Result, clock/dispatchers, formatters)
│   ├── designsystem/        (M3 theme, reusable components)
│   ├── navigation/          (destinations, NavHost)
│   ├── database/            (Room entities/dao/migrations) [Phase 3+]
│   ├── datastore/           (prefs) [Phase 3+]
│   ├── security/            (Keystore/encryption boundary) [only if needed]
│   ├── integrity/           (SHA-256, manifest/source verification)
│   └── documents/           (SAF/file IO)
├── domain/
│   ├── model/               (AuditFinding, EvidenceDocument, CaseEvent, SourceRef...)
│   ├── repository/          (interfaces)
│   └── usecase/             (audit/import/export/timeline)
├── data/
│   ├── local/               (Room/DataStore/file adapters)
│   ├── repository/          (impls)
│   └── mapper/
├── integration/
│   └── python/              (ONLY if Chaquopy chosen; strict JSON contract)
└── feature/
    ├── dashboard/
    ├── scanner/
    ├── timeline/
    ├── lawexplorer/
    ├── plancomparison/
    ├── evidence/
    ├── copilot/
    ├── letters/
    ├── resources/
    └── trust/
```

## Dependency rules (enforce in review/CI later)

- `feature/*` -> `domain/*`, `core/designsystem`, `core/navigation`, `core/common`.
- `feature/*` must NOT depend on other `feature/*` directly (share via domain/core).
- `data/*` -> `domain/*`, `core/database|datastore|documents|security|integrity`.
- `domain/*` -> Kotlin stdlib / domain models only (no Android framework, no Compose, no Python).
- `integration/python/*` -> Chaquopy/Python boundary only; called from data/usecase layer, never from Composables.
- Composables/ViewModels must NOT call Python/SAF/Room directly.

## Migration note

Current code is small and flat under `com.keystone.health`. Do not mass-move it while also changing behavior. Introduce new packages alongside existing classes, then migrate call sites one feature at a time with tests.
