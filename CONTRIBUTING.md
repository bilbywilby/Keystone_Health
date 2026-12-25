# Contributing

Thanks for helping Keystone Health. This repo is a folded monorepo: read
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) first.

## Ground rules

- **Never commit real member data.** Use synthetic fixtures only. Salts, keys,
  keystores and `.antigem/` runtime state stay out of git.
- Keep the audit path network-free.
- Outputs are informational, not legal advice: cite the statute, never promise
  an outcome.

## Making a change

1. Fork or branch off `main`.
2. Make the smallest change that solves the problem, with tests:
   - Python: `PYTHONPATH=. python3 -m pytest -q tests`
   - Kotlin/Compose: `cd keystone-health-ui && ./gradlew test` (JVM) and
     `./gradlew connectedAndroidTest` with a device for UI tests.
3. Regenerate the root ledger and commit it with your change:
   ```sh
   python3 keystone-health-ui/scripts/manifest_tool.py write
   python3 keystone-health-ui/scripts/manifest_tool.py check
   ```
   The pre-push hook refuses a push whose tree does not match
   `MANIFEST.sha256`.
4. Open a pull request using the template.

## Style

- Python: standard library first; type hints; no new runtime dependencies
  without a discussion.
- Kotlin: immutable UI state, exact cents (`Long`) or `BigDecimal` for money,
  never `Double`; content descriptions for every icon-only control.

## Reporting problems

- Bugs and ideas: GitHub issues (templates provided).
- Security issues: see [`SECURITY.md`](SECURITY.md) - never a public issue.
