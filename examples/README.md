# Real-world Examples (Synthetic)

These examples are **synthetic** (no real PHI). They show typical inputs for
Keystone Health scripts.

## 1) Sanitize an EOB (invisible chars / homoglyph demo)

```sh
python3 scripts/sanitize_eob.py examples/eob_with_invisible_chars.txt
python3 scripts/sanitize_eob.py examples/eob_sample.txt
```

## 2) Build a deterministic appeal packet (bilingual bundle)

```sh
# usage: compile_appeal_packet.py <template_seed.json> [notice_date] [receipt_date] [language]
python3 scripts/compile_appeal_packet.py examples/appeal_packet_input.json 2026-11-01 2026-11-06 en
python3 scripts/compile_appeal_packet.py examples/appeal_packet_input.json 2026-11-01 2026-11-06 es
# writes appeal_dispute_bundle.txt in the current directory
```

## 3) Rules time machine (replay a historical claim)

```sh
python3 scripts/rules_time_machine.py replay CLM-2026-001234 2026-03-15
python3 scripts/rules_time_machine.py rules 2026-03-15
python3 scripts/rules_time_machine.py provenance
```

## 4) Bill wizard triage (read-only API/manifest gate)

```sh
sh scripts/triage_bill_wizard_models.sh .
KH_LAYOUT=auto sh scripts/triage_bill_wizard_models.sh .
```

## 5) Practice scenarios (synthetic red-team packets)

```sh
python3 scripts/check_scenarios.py examples/scenarios
```

Scenarios include: surprise out-of-network ER bill (No Surprises Act review),
PA outpatient coinsurance/cap review, and nonprofit 501(r) / ECA moratorium review.

## 6) One-command synthetic demo (runs in $TMPDIR)

```sh
sh scripts/demo_examples.sh
```

## 7) Wildcard gates (sidecar/rules/clauses/replay/SOL)

```sh
sh scripts/wildcard_gates.sh
```

## 8) One-command repo health check (read-only)

```sh
sh scripts/verify_repo_health.sh
```

Runs: manifest integrity, scenario validation, synthetic demo (tempdir), BillWizard triage gate, Python unit tests, wildcard smoke tests.

## 9) Advanced forensic tools (stdlib-only)

```sh
# Intake gate (bounded sanitize + quarantine + manifest)
python3 scripts/intake_gate.py ingest examples/adversarial/claims_malformed.jsonl --out "$TMPDIR/intake_out"
python3 scripts/intake_gate.py replay "$TMPDIR/intake_out/quarantine.jsonl" --out "$TMPDIR/intake_replay"

# Unified claim/EOB intake pipeline (intake gate + sanitize_eob)
python3 scripts/claim_intake_pipeline.py examples/eob_sample.txt --out "$TMPDIR/claim_intake"

python3 scripts/rules_shadow_diff.py Health/resources/statute_rules.sample.json Health/resources/statute_rules.sample.json
python3 scripts/verify_appeal_packet.py examples/appeal_packet_input.json
python3 scripts/check_fold_drift.py . .
python3 scripts/sol_interval.py 2025-01-01 2025-01-10 5 30
python3 scripts/replay_quarantine.py examples/adversarial/ocr_homoglyph.txt
python3 scripts/check_bilingual_lock.py examples/adversarial/clauses_en_es.json
python3 scripts/make_case_bundle.py examples/appeal_packet_input.json --out "$TMPDIR/keystone_case_bundle"

# Verify/extract a release bundle (sha256 sidecar required)
# sh scripts/extract_snapshot.sh --archive snapshot.tar.zst --sha256 snapshot.tar.zst.sha256 --dest "$TMPDIR/snapshot"
# sh scripts/extract_snapshot.sh --bundle repo.bundle --sha256 repo.bundle.sha256 --dest "$TMPDIR/repo"
# Real-case mode (review output for PII before sharing):
# python3 scripts/make_case_bundle.py case.json --packet-json examples/appeal_packet_input.json --sanitize-text eob.txt --out "$TMPDIR/case_bundle" --strict
```

## 10) Run all local checks

```sh
./scripts/run_all_checks.sh   # Keystone Health (space repo)
python3 -m unittest discover -s tests -p 'test_*.py'   # Keystone_Health repo
```

Notes:
- Use `$TMPDIR` for scratch output on Termux/AntiGem.
- Do not paste real PHI into examples or commits.
