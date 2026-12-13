# Architecture decision records

ADR numbers are unique. The staged F-Droid serving plan is recorded in 0005,
not in a second 0004.

| ADR | Title | Status |
|---|---|---|
| 0001 | Split REF-008 | Accepted |
| 0002 | Atomic citation discipline | Accepted |
| 0003 | Evidence immutability | Accepted |
| 0004 | F-Droid distribution path: Kotlin/Android over pure bash | Accepted |
| 0005 | Serving architecture: staged WSL2 gate, then Tailscale Serve migration | Accepted |

Notes:

- `0004` answers "bash or Kotlin for F-Droid?" - Kotlin/Android is the app path;
  bash remains the local/Termux path.
- `0005` sequences the serving work: Phase 1 keeps the Windows/WSL2 runtime gate,
  Phase 2 migrates to the dedicated Ubuntu host behind `tailscale serve`.
- The probe scripts accept both `http://` and `https://` as of `391bcca`, so the
  Phase 2 TLS form needs no separate flag.
