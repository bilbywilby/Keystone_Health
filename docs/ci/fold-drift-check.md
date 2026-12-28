# Fold Drift Gate (CI)

`Fold Drift Gate` prevents `folded_sources/Keystone_Health` from silently drifting away from the source files it mirrors.

## Workflow

- `.github/workflows/fold-drift.yml`
- Runs on `push`/`pull_request` to `main` (and `master` where configured).
- Uses pinned GitHub Actions SHAs (no floating tags).
- Executes `sh scripts/check_fold_drift_defaults.sh`.

## Behavior

- If `folded_sources/Keystone_Health` is absent: **SKIP (exit 0)**. This keeps forks/trimmed checkouts green.
- If present: compares selected source files against the folded snapshot via `scripts/check_fold_drift.py` and fails on drift.

## Make required (GitHub branch protection)

1. Repo Settings → Branches → branch protection rule for `main` (or `master`).
2. Enable "Require status checks to pass before merging".
3. Select the status check **`Fold Drift Gate / fold-drift`** (name may appear as the workflow/job name after it runs once).
4. Keep "Require branches to be up to date" as your policy prefers.

## Local check

```sh
sh scripts/check_fold_drift_defaults.sh
```

If drift is reported, sync the changed file(s) into `folded_sources/Keystone_Health/` (and refresh the folded snapshot manifest when applicable) before pushing.
