# Privacy and threat model

Scope: the Keystone Health audit app and the optional community features
(anonymized publishing, corroboration, dashboards, ownership graph).

This is an engineering document, not legal advice. Regulatory claims stay
`verified = false` until a primary source (URL, quote, effective date) is
recorded.

## Non-goals

- Defending against a compromised operating system or rooted device.
- Protecting data the member deliberately shares outside the app (screenshots,
  clipboard, email).
- Providing legal representation.

## Data inventory

| Data | Sensitivity | Where it lives | Retention |
|---|---|---|---|
| Bills, EOBs, denial letters (PDF/JPG) | High (PHI) | App-private storage, encrypted | Until member deletes |
| Extracted claim fields | High | Local database | Until member deletes |
| Name, DOB, address, member/Medicaid ID | Direct identifiers | Never persisted in clear in export paths; HMAC tokens for joins | Session / local record only |
| Audit findings | Medium | Local database | Until member deletes |
| Anonymized published case | Low-Medium (residual quasi-identifiers) | Community server | Versioned; supersede-only |
| Corroboration votes | Medium | Community server | With the case |
| Ownership graph edges | Public but reputation-sensitive | Community server | With source citations |
| Logs | Medium | App-private | Short, PII-free |

## Trust boundaries

```text
[SAF file] --> [App sandbox] --> [Local DB] --> [Redaction gate] --> [Server]
                    |                                                   |
                    +--> [Clipboard / share sheet]                      +--> [Public dashboard]
                    +--> [Notifications]                                +--> [Open data snapshots]
                    +--> [Backups]
```

Every arrow crossing a boundary needs (a) explicit member consent, (b) a
checksum or token boundary, and (c) a log entry without content.

## Actors

- Member (owner of the data).
- Someone with physical access to the unlocked device.
- Malicious app on the same device (sandbox escape, clipboard, overlay).
- Network attacker (public Wi-Fi, DNS interception).
- Payer / collector / broker (the subject of the audit).
- Server operator and other community members.
- Abusive ex-partner or family member (the highest-risk real-world case).
- Insider or compromised release artifact.

## STRIDE

| Threat | Example | Mitigation | Residual |
|---|---|---|---|
| Spoofing | Fake insurer call/letter asks for IDs | Scam shield: verify numbers from the EOB, never pay by gift card | User judgment |
| Tampering | Modified APK/bundle/manifest | SHA-256 manifest, signed releases, APK signature check, hash-chained audit log | Compromised signing key |
| Repudiation | "I never filed that" | Append-only local audit trail with timestamps | Device clock |
| Information disclosure | Re-identification from county + CPT + month | k-anonymity (k>=11), DP aggregates, amount/date generalization | Small rural cells; rare codes |
| Denial of service | Malformed XML/PDF/ZIP bomb | Streaming parsers, size limits, timeouts, no auto-execution | OOM on huge inputs |
| Elevation of privilege | Exported Android components, WebView bridge | Minimal exported surface, immutable PendingIntents, no JS bridge | OS-level bugs |

## LINDDUN privacy threats

| Threat | Where it appears | Mitigation |
|---|---|---|
| Linkability | HMAC tokens stable across releases/exports | Per-publication key, destroyed after use; never reuse local keys publicly |
| Identifiability | County + denial code + month + amount | Generalization, bucketing, small-cell suppression |
| Non-repudiation | Hash chain proves what the member did | Keep it local; publish only member-approved summaries |
| Detectability | Notification text, clipboard, recents screen | Sensitive-content flags, redacted notifications, auto-clear |
| Disclosure | Logs, crash reports, backups | PII-free logging, opt-in redacted reports, encrypted backups |
| Unawareness | Member doesn't know what still identifies them | "What could still identify you" panel before publish |
| Non-compliance | Retaining data after deletion request | Retention policy + tested deletion |
| Policy | Changing privacy terms | Versioned consent with revocation |

## Mapping to the add-on catalog

| Add-on | Privacy control | Notes |
|---|---|---|
| #51 k-anonymity gatekeeper | Generalize or hold until k is met | k>=11 recommended for health data, not 5 |
| #52 noisy aggregates | Laplace with sensitivity 1 | Clip contributions; report intervals; track epsilon |
| #53 Sybil-resistant corroboration | Evidence-backed attestations | Match locally; do not upload the voter's record |
| #54 Evidence tiers | Tier 2+ only for charts | Tier 1 is self-reported |
| #55 Confounder-aware correlation | Permutation test + BH correction | Association only; pre-register hypotheses |
| #56 Sourced ownership graph | Source + retrieval date per edge | No source, no edge; correction path |
| #57 Complaint guardrails | Structured categories, no free text naming | Legal review before launch |
| #58 Deadline rules file | Versioned rules with source + last-verified date | Count from the notice date, never arrival |

## Differential privacy policy

- Treat every published snapshot as composing with earlier ones: maintain an
  epsilon ledger across releases.
- One contribution per person per cell; clip before adding noise.
- Suppress cells below k; merge small counties into regions.
- Post-process for consistency (county totals sum to the region) rather than
  adding noise twice.
- Retractions supersede a snapshot; they never unpublish it.

## Ownership graph and reputation risk

Each node and edge requires: primary source, retrieval date, status
(`alleged`/`confirmed`), and a correction/appeal path. Unsourced or disputed
edges are not rendered. This is a defamation exposure, not just a data-quality
one.

## Operations

- Permissions: app-private storage; `INTERNET` only if community features are
  enabled; no location permission.
- Backups: encrypted, member-controlled, restore-tested.
- Incident response: revocation path for published snapshots, contact for
  affected members, no secret material in logs.
- Deletion: member-initiated deletion removes local records; published
  snapshots are superseded and marked retracted.

## Unverified legal assumptions

Keep these `verified = false` until sourced:

- PA grievance/fair-hearing/external-review deadlines and the hearing forum
  (60/120/15 days and benefits continuation are reported by the user from
  HealthChoices materials; confirm per plan type and notice).
- Whether the No Surprises Act applies to Medicaid (the user's understanding:
  it is a commercial-plan rule; Medicaid has separate balance-billing rules).
- Keystone First (Medicaid) vs. Keystone Health Plan East/West (commercial).
- Any statutory citation not present in the repository with a URL and quote.

## Verification checklist

- [ ] k-anonymity and suppression tested with fixture cohorts.
- [ ] Epsilon ledger sums correctly across two releases.
- [ ] Manifest and bundle verification in CI.
- [ ] Clipboard/notification redaction tests.
- `grep`-style secret scan on every commit.
- [ ] Deletion path tested (local + superseded snapshot).
