# ADR 0006: Compose Add-on Boundary

- Status: Accepted — implementation pending
- Decision: Option A — separate `:addons` module
- Existing application namespace: `com.keystone.health`

## Context

The existing Android application uses Views/XML. Compose and Material 3
are migration targets, not assumptions about the current application.

A full replacement would unnecessarily increase migration risk and could
disrupt existing screens and workflows.

## Decision

Introduce a separate Android `:addons` module for new Compose features.

The existing application remains the host application. Existing screens
remain operational while new features are introduced incrementally.

The initial Compose scope is:

1. Evidence Vault
2. Forensic Dashboard
3. Bill/EOB importer

## Boundaries

- Existing application remains the launchable application.
- New Compose code must not duplicate existing business logic.
- Python audit rules remain authoritative for audit evaluations.
- Android integration uses explicit, validated data contracts.
- Existing package declarations and Gradle configuration must be inspected
  before implementation.
- No namespace migration is authorized by this ADR.

## Consequences

Positive:
- Incremental migration.
- Isolated Compose dependencies.
- Easier feature-level testing.
- Existing Views/XML functionality remains available.

Trade-offs:
- Additional Gradle module configuration.
- Explicit navigation and integration boundaries are required.
- Shared design resources must be managed deliberately.

## Implementation gate

Before changing Gradle files:

1. Inspect the existing settings and build scripts.
2. Confirm plugin and Kotlin versions.
3. Confirm the existing application module path.
4. Confirm dependency and SDK compatibility.
5. Add `:addons` without replacing existing configuration.

## Deferred decisions

- Whether the add-on module is a library or dynamic feature.
- Final navigation integration.
- Room database ownership.
- Python integration mechanism.
- Release packaging strategy.

These decisions require implementation-level inspection.
