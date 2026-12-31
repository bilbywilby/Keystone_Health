# Keystone Expressive M3 Audit Add‑Ons

## Implementation Matrix

| Add-On | M3 Surface | Domain Boundary | Offline / Integrity Guardrail |
|---|---|---|---|
| Adaptive Claim Triage Hub | ListDetailPaneScaffold | Claim/line/EOB/CPT | Room + SAF; preserve selected item and pane role |
| Rating-Area & County Comparator | NavigationSuiteScaffold | RA1–RA9 / county / plan year | Versioned reference data + 67-county lock |
| Stateful Intake & Redaction | TextFieldState / FilterChip | Claim transcription / PII policy | Stable across rotation; explicit redaction preview |
| Appeal & IDR Timeline Rail | SegmentedListItem | Deadline / acknowledgment / review clocks | UTC ISO, event provenance, no hidden calendar assumptions |
| Benchmark Confidence Guard | ModalBottomSheet / Tooltip | Verified / MAD / missing benchmark | Never promote missing evidence to verified |
| Multi-Stage Audit Progress | LinearWavyProgressIndicator | Local deterministic stages | No indeterminate state for hash/NCCI/exact-cents stages |
| Rate-Filing Exhibit Strip | HorizontalCarousel | Filing PDF/table snapshots | Hash source evidence and TalkBack focus order |
| Billed vs. Allowed Diff | SupportingPaneScaffold | Exact-cents variance math | BigDecimal display only; Long cents in state |
| Denial Code & Modifiers Matrix | SearchBar / Chip | CARC/RARC/HCPCS/NCCI | Offline indexes, normalization, no silent fallback |
| Evidence & Attestation Sheet | Extended FAB / Tonal Surface | PDF/CSV/JSONL/MANIFEST/Ed25519 | Staged private file; redaction before share |

## Shared Contract

- Pure domain logic stays outside Compose.
- Exact financial state uses integer cents or BigDecimal, never Double for decisions.
- Missing evidence remains a separate status from PASS/FAIL.
- Every export carries a redaction summary and manifest status.
- Every interactive node has TalkBack semantics and 48.dp target coverage.
