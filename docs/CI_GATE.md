# CI / Release Gate (Termux / POSIX)

The following gate must pass before any `git push origin main`.

## 1. Python test suites
```bash
python3 -m pytest tests/ --tb=short -q
python3 -m pytest pa_audit/tests/test_audit.py -v
```

## 2. Reference-data integrity
```bash
python3 scripts/reference_integrity_check.py
```

This validates RA1–RA9, all 67 unique Pennsylvania counties, MPFS data, CARC/RARC data, and regulatory resources.

## 3. MANIFEST.sha256 byte sorting (LC_ALL=C sort -k2)
```bash
LC_ALL=C sort -c -k2 MANIFEST.sha256
```

## 3. MANIFEST digest verification
```bash
python3 scripts/verify_manifest.py
```

## 4. Git state check
```bash
git status --short
git rev-list --left-right --count '@{upstream}...HEAD'
```

## 5. Regenerate manifest (only when files change)
```bash
python3 scripts/regen_manifest.py .
git add MANIFEST.sha256
```

The pre-commit hook `.githooks/pre-commit` enforces the same ordering and digest checks automatically. If it blocks, regenerate the manifest and re-stage.
