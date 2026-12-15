# Port plan: evidence-vault (last)

- Bind to existing `schema/evidence_record.schema.json` and `tools/tsa_verify.py`.
- No parallel schema, no parallel trust machinery.
- Verification at sync/ingest boundaries, not lazily at render.
- Own commits with full granularity; design review before any signature change.
