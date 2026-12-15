# ADR-0007: Dispute-packet single pipeline

**Status:** Accepted

## Decision
`src/dispute_packet_export.py` is the only dispute-packet composer/writer. Paired/addon composition must be absorbed into it (no second composer module).

The `AuditFinding -> packet dict` adapter was relocated into `dispute_packet_export.py` when the second caller arrived (`audit_report_cli` imports it).

## Contract anchors
- `schema/dispute_packet.schema.json` governs packet envelope.
- `packet_kind`: `full_audit_packet` | `on_device_check_summary` (unused `claim_summary` removed).
- `packet_spec_version`: `"1"` (widen enum only when schema widens).
- CLI exit codes: `2` usage/input, `3` fail-on-critical, `4` notice-readiness blocked, `5` overwrite preflight (before audit work), `6` packet export write failure.

## Consequences
Any signature change discovered mid-port requires design review before implementation. Packet emitters must stay schema-compatible and PII-safe.
