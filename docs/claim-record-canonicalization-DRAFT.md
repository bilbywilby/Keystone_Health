# ClaimRecord Canonicalization Plan

- Status: Draft — no Python model changes authorized
- Scope: Android importer and Python audit interchange

## 1. Known duplicate definitions

The repository inventory identified three definitions:

- `src/audit_types.py:92`
- `src/ingestion_guards.py:62`
- `src/schema.py:846`

Their semantic equivalence has not yet been established.

## 2. Immediate decision

Do not delete, rename, or consolidate these definitions during the
Android Compose foundation milestone.

The Android importer must not guess which Python class is canonical.

## 3. Required comparison

Before selecting a canonical representation, compare:

- field names and types;
- required versus optional fields;
- validation behavior;
- default values;
- date and currency representations;
- serialization and deserialization behavior;
- downstream audit-engine consumers;
- ingestion and security constraints.

## 4. Proposed interchange boundary

Android should eventually submit a versioned JSON representation.

The interchange contract should:

- be independent of Kotlin implementation classes;
- validate before audit execution;
- preserve source document references;
- distinguish user-entered from extracted values;
- retain extraction provenance;
- reject malformed or ambiguous financial values;
- avoid logging PHI.

## 5. Proposed importer provenance

For extracted fields, preserve:

- extraction method;
- review status;
- user-corrected status;
- source evidence UID;
- extraction timestamp where applicable.

Unreviewed extracted values must not silently become verified claim facts.

## 6. Canonicalization gate

Choose the canonical Python model only after a consumer and compatibility
audit.

Preferred outcome: one authoritative model with explicit adapters for
legacy consumers, rather than three independently evolving definitions.

## 7. Tests required before consolidation

- Existing ingestion tests pass.
- Existing audit tests pass.
- Serialization round-trip tests pass.
- Invalid input is rejected.
- Legacy input compatibility is documented.
- No existing consumer silently changes behavior.

## 8. Deferred

No ClaimRecord migration, database rewrite, or audit-engine refactor is
included in this draft.
