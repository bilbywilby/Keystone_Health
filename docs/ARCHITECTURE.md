# Architecture

Keystone Health is a folded monorepo: several standalone Keystone projects
live as subdirectories of this repository, and the shared Python audit engine
sits at the root.

## Repository map

| Path | What it is |
| --- | --- |
| `src/` | Shared Python audit modules (engine, schema, ledger, PII scrubbing, crypto boundary, rules) |
| `fixtures/` | Claim fixtures used by the end-to-end tests |
| `tests/` | Root contract tests (`pytest`) for the shared modules |
| `scripts/` | Repo tooling: manifests, annotated-tag publishing, verification harnesses |
| `verify/`, `*_verify/` | Executable Kotlin assertion harnesses (no test framework required) |
| `core/`, `feature/` | Kotlin domain/data/feature modules for the M3 app |
| `keystone-health-ui/` | Jetpack Compose Material 3 Android app (the patient-facing UI) |
| `Pennsylvania_Health_Insurance_2026/` | PA 2026 insurance audit project (rules, CLI, golden fixtures) |
| `Pennsylvania_Health_Insurance_November_2026/` | November 2026 carrier filings audit |
| `Pennsylvania_Healthcare_September_2026/` | September 2026 healthcare audit sources |
| `keystone-audit/` | Standalone audit engine package |
| `keystone-mini-apps/` | AntiGem mini apps (claim check, packet builder, export viewer, …) |
| `keystone-health-tui/` | Terminal UI |
| `keystone-citation-auditor/` | Citation auditor |
| `keystone_health_beta/` | Beta line of the Keystone Health app |
| `keystone_forms_kit/` | Form kit |
| `fdroid-golden-repo/` | F-Droid metadata and golden repository assets |
| `Keystone_Health_downloadable_files/` | Published downloadable documents |
| `docs/` | Architecture, policies and recovery notes |

## Invariants

1. **One root ledger.** `MANIFEST.sha256` lists every tracked and
   untracked-but-not-ignored file except itself, `local.properties`,
   `keystore.properties` and the excluded build/cache directories. It is
   sorted in `LC_ALL=C` byte order.
2. **The hook validates the pushed tree.** `.githooks/pre-push` (enabled by
   `core.hooksPath=.githooks`) recomputes the manifest from each pushed
   commit's tree and refuses a push when it differs.
3. **Privacy first.** Real member data, salts and keys are never committed:
   `.antigem/`, `data/` runtime state, keystores and salt files are ignored.
   Fixtures are synthetic.
4. **No network in the Python audit path.** Rules and verification are local;
   the only network use is CI fetching dependencies.
5. **Informational, not legal advice.** Outputs cite statutes but never
   promise an outcome.

## CI

| Workflow | Purpose |
| --- | --- |
| `Audit Verify` | Kotlin harnesses + audit checks |
| `Build & Test` | Builds the Android app and runs the JVM test suites |
| `Hook and Manifest Parity` | Verifies hook parity and `MANIFEST.sha256` across branches |
| `Publish Annotated Tag Tests` | Tests the annotated-tag publishing script |
