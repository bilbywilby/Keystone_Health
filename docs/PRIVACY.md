# Privacy and data handling

Keystone Health Audit is designed to run locally.

- **No network calls at runtime.** The audit engine, rule modules, and ledger
  tooling operate on local files; there is no telemetry or analytics.
- **No raw identifiers in outputs.** Patient identifiers are tokenized with a
  salted HMAC-SHA256 scrubber before records reach ledgers or reports.
  Pseudonymized tokens are still personal data and are treated as such.
- **Local storage only.** Ledgers and reports are written under the app's
  private storage with `0600` files and `0700` directories.
- **Aggregate releases are suppressed.** Public aggregates use small-cell
  suppression (`k >= 11`) and hold named entities for human review.
- **No data sale or sharing.** The app does not transmit user data to the
  developer or third parties.

This is technical documentation, not legal advice. A full policy must be
reviewed before any public release.
