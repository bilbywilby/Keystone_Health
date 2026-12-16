# bilbywilby/ios-sideloading-guides

Reference documentation for iOS/iPadOS sideloading methods, DNS and certificate setup, refresh and revocation lifecycles, and fault triage.

## Documentation Index

* **[Sideloading Overview & Quick Reference](docs/sideloading/README.md):** Scope, shared safety rules, terminology, quick-start routing, and workflow quick-reference table.
* **[Methods Comparison](docs/sideloading/methods-comparison.md):** Comparison matrix across signing methods, renewal cycles, PC/network requirements, revocation exposure, and iOS version notes.
* **[Enterprise & DNS Setup](docs/sideloading/enterprise-dns-setup.md):** DNS profile configuration, installation cycles, and rollback steps for misconfigured profiles or overrides.
* **[Refresh & Revocation](docs/sideloading/refresh-and-revocation.md):** 7-day refresh rules, Wi-Fi and WireGuard loopback requirements, account/App ID limits, and iOS-version blacklist behavior.
* **[Troubleshooting Runbook](docs/sideloading/troubleshooting.md):** Symptom lookup table, ordered diagnostic checks, remediation steps, and post-change verification checklist.

## Shared Guardrails

* **Account hygiene:** Avoid using a primary Apple ID on untrusted signing paths.
* **DNS integrity:** Keep required DNS profiles active when specified; do not switch to Automatic or allow conflicting profiles or VPNs to override them.
* **OS version awareness:** Check iOS/iPadOS eligibility before updating or applying version-specific signing or blacklist paths.
* **Local verification:** Confirm DNS state, certificate/profile trust, app launch behavior, and data backups on target hardware after changes.

## Repository Layout

```text
.
├── README.md
└── docs/
    └── sideloading/
        ├── README.md
        ├── methods-comparison.md
        ├── enterprise-dns-setup.md
        ├── refresh-and-revocation.md
        └── troubleshooting.md