# Cross-Repository Reconciliation Checklist

Status: reference trees are not on this device yet. Tools are ready.

## Scope & baselines

- **Local candidate:** `~/projects/keystone-audit` (`schema.py`, `audit_engine.py`, `cli.py`; 105 passing tests).
- **Target reference 1 (`keystone_health`):** active baseline (HEAD `4e4e113` / `8e3088f` / v2.1 handover, Phase 0 Android/Chaquopy/Ed25519 boundary), tracking `src/schema.py`, `src/audit_engine.py`, `src/engine.py`, `src/plugin_loader.py`, `src/crypto_boundary.py`, `src/state_processors.py`, `scripts/repo_verify.py`, `MANIFEST.sha256`.
- **Target reference 2 (`PA_Health_Folded_2026`):** folded repo (`schema-redesign-wip`, commits around `97c0a2b` / `0c8faae`), tracking v2 `src/schema.py`, `src/audit_engine.py`, pending v2 ports in `src/intake.py`, `src/response_generator.py`, `reconcile_fold_manifest.py`, `FOLD_MANIFEST.json`, `FOLD_MANIFEST.sha256`.

## Workflow

1. **Transfer a verified bundle** (`.bundle` + `.sha256`) from the companion device, then:
   ```bash
   bash scripts/import_baseline_bundle.sh \
     --bundle keystone_health.bundle \
     --sha256 keystone_health.bundle.sha256 \
     --dest ~/workspace/keystone_health --run-tests
   ```
2. **Inventory the differences** against the local candidate:
   ```bash
   python3 scripts/reconcile_inventory.py \
     --left ~/projects/keystone-audit \
     --right ~/workspace/keystone_health/src
   ```
   Exit 0 = identical, 2 = differences. `--json` for a machine-readable report.
3. **Review the surface areas** in priority order:
   - schema enums and field names (`schema.py`)
   - statutory rules: 42 Pa.C.S. § 5525(a), NSA 42 U.S.C. § 300gg-111 / 45 CFR Part 149, 26 U.S.C. § 501(r)(6)
   - Decimal rounding and variance math
   - `PiiSanitizer` salt/key handling
4. **Run each tree's own gates before porting anything:**
   - `keystone-audit`: `./run_tests.sh`
   - `keystone_health`: `scripts/repo_verify.py manifest-check` + `sha256sum -c MANIFEST.sha256`
   - `PA_Health_Folded_2026`: `reconcile_fold_manifest.py` + `FOLD_MANIFEST.sha256`

## Transfer formats accepted

Git bundle (+ `.sha256`), a cloned repository, or an rsync/SSH copy into a workspace directory outside the candidate repo.

Not legal advice; verify current statutory text before relying on it.
