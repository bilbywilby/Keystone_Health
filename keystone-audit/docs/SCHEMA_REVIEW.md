# Schema review & integration readiness (local baseline)

Checkpoint: `~/projects/keystone-audit` (schema.py, audit_engine.py, cli.py).
The v1.3 change set itself lives on the companion device; this review records
the local baseline and the checks to run when it lands.

## 1. Concurrency / determinism gate

Five consecutive full-suite runs: **5/5 OK** (105 tests each).
Artifacts are deterministic: the suite builds no shared state across runs, and
the manifest discipline (LC_ALL=C ordering, atomic writes) is enforced by the
repo tooling in keystone_health.

## 2. Money & rounding contract (verified)

- Money is accepted as integer cents or a decimal string; **floats are
  rejected** (`"floating-point money is not accepted; use integer cents or a
  decimal string"`).
- More than two decimal places is **rejected, never silently rounded**
  (`cents != cents.to_integral_value()`), which is the correct audit posture:
  a value with sub-cent precision is an input error, not something to round.
- Negative amounts are rejected.
- Internally everything is integer cents (`int(cents)`), and the Kotlin side
  uses the same representation (`Cents` value class over `Long`,
  `BigDecimal.movePointLeft(2)` for display), so the Kotlin/Python boundary is
  cents-exact with no float in between.

## 3. Nullability & defaults (verified)

- `nsa_cost_share_ceiling: Decimal | None` -- optional, but range-checked
  (`0 < ceiling <= 1`) when present.
- `mpfs_review_multiple: Decimal = Decimal("2.0")` -- explicit default with a
  `>= 1` validation.
- Dataclasses use explicit defaults; no mutable default arguments were found.

## 4. Gaps to close with v1.3

1. **No `SCHEMA_VERSION` constant anywhere** in `src/` -- add one and stamp it
   into serialized records so readers can detect v1.x vs v1.3 payloads.
2. **No migration test** for persisted stores -- add a fixture of a v1.x record
   and assert the v1.3 reader still parses it (backward compatibility).
3. **Rounding policy is implicit** -- document "reject >2dp, never round" in
   the schema docstring so downstream consumers do not add `quantize()`.
4. **Cross-language contract** -- when v1.3 adds fields, mirror them in the
   Kotlin `ClaimAuditRecord` and re-run the parity fixtures.

## 5. Rollback readiness

- `keystone-audit` is a Git repository with `origin`
  (`bilbywilby/keystone-audit`, main). Rollback = `git revert <sha>`.
- `keystone-health-ui` keeps MANIFEST.sha256 as a full-tree ledger, so any
  persisted-store schema change can be validated against the previous commit.
- Keep a bundle backup before merging v1.3: `git bundle create
  keystone-audit-pre-v1.3.bundle --all` plus its `.sha256`.

Not legal advice; statutory references are informational.
