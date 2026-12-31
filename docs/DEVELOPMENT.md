# Development Guide

This repo is a Kotlin/Android/Compose project with Python audit engines and Python tests. It runs on Termux/Linux (POSIX) and uses the pre-commit hook `keystone-release-guard` (see `.githooks/pre-commit`).

## Prerequisites

- Python 3.10+ with `pytest`, `unittest`, and `hashlib` (stdlib).
- `git`, `sort`, `sha256sum` (coreutils) or equivalent.
- For Android/Kotlin work: JDK 17+, Android SDK 36, Gradle wrapper (if available).

## Run the Python test suites

```bash
python3 -m pytest tests/ --tb=short -q
python3 -m pytest pa_audit/tests/test_audit.py -v
```

## Regenerate MANIFEST.sha256

```bash
python3 scripts/regen_manifest.py .
```

This rewrites `MANIFEST.sha256` using:
- HEAD blob SHA‑256 for clean tracked files
- working‑tree bytes for dirty/staged files

Then stage the manifest:

```bash
git add MANIFEST.sha256
```

## Check MANIFEST ordering

```bash
LC_ALL=C sort -c -k2 MANIFEST.sha256
```

## Add a new add‑on (pattern)

1. Create a Compose file in `keystone-health-ui/ui/m3/addons/` named `<AddOnName>.kt`.
2. Define its model data classes and a composable function with:
   - detailed KDoc comments,
   - Material 3 surfaces as specified,
   - semantics bindings (`contentDescription`, `stateDescription`, `heading()`, `liveRegion`).
3. Add model tests under `keystone-health-ui/ui-tests/jvm/`.
4. Add the file to the repo, regenerate the manifest, and commit.

See `docs/ADDONS.md` for the list of the 10 add‑ons and their contracts.

## Lint (if ktlint is available)

```bash
ktlint --format keystone-health-ui/ui/m3/addons/*.kt keystone-health-ui/src/main/kotlin/com/antigem/auditutils/*.kt
```
