# Port plan: dispute-packet absorption (next)

Binding constraints (ADR-0007): single pipeline; no second composer.

- Keep `src/dispute_packet_export.py` as the only composer/writer.
- Adapter already relocated: `audit_finding_to_packet_dict()` lives in exporter; CLI imports it.
- Absorb any remaining pa_addons composition as exported functions in the same module.
- If a signature change is required, stop for design review before implementing.
- Add/extend parity tests before merge; manifest regen per commit.
