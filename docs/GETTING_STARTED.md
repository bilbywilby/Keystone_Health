# Getting started

Keystone Health helps Pennsylvania patients and advocates understand medical bills, insurance denials, and appeal deadlines. This guide gets you from zero to running.

> **Informational only — not medical or legal advice.** Use synthetic/test data. Never share real member data.

## 1. Get the code / release

### Option A — download a release (easiest)

Use the safe helper (verifies SHA-256 and blocks zip-slip/path traversal/symlinks). Supports `.zip` and `.tar.gz`/`.tgz`/`.tar`:

```sh
scripts/download_and_unpack.sh \
  --url "https://github.com/bilbywilby/Keystone_Health/releases/download/vX.Y.Z/<asset>.zip" \
  --sha256 <asset>.zip.sha256 \
  --out ./keystone-release
```

Already have the file?

```sh
scripts/download_and_unpack.sh --file ./<asset>.zip --sha256 <sha256-or-file> --out ./keystone-release
```

Inspect before unpacking (no writes):

```sh
scripts/download_and_unpack.sh --file ./<asset>.zip --sha256 <sha256-or-file> --list
```

### Option B — clone the repo (developers)

```sh
git clone https://github.com/bilbywilby/Keystone_Health.git
cd Keystone_Health
```

## 2. Verify integrity (recommended)

```sh
python3 scripts/verify_manifest.py .
# Expected: OK: <N> tracked files verified against MANIFEST.sha256
```

## 3. Run the Python audit engine

The engine is pure Python (stdlib) and works with synthetic fixtures:

```sh
python3 -m pip install -r requirements-ci.txt
make check
# or: PYTHONPATH=. python3 -m pytest -q tests
```

To audit a claim fixture (example):

```sh
PYTHONPATH=. python3 -m src.audit_engine
```

(See `src/` and `fixtures/claims/` for the schema and sample inputs.)

## 4. Build the Android app (optional)

The Android UI lives in `keystone-health-ui/`:

```sh
cd keystone-health-ui
./gradlew test
# For a debug APK: ./gradlew assembleDebug
```

See [PUBLIC_TESTING.md](PUBLIC_TESTING.md) for the test APK and [RELEASE_SIGNING.md](RELEASE_SIGNING.md) for release builds.

## 5. Safety checklist

- Use **synthetic data only** (no real names, SSNs, member IDs, DOBs, bills).
- Do not commit `.antigem/`, salts, keys, or keystores.
- Treat outputs as informational; confirm with the cited statute/source.

## Need help?

- [Docs index](INDEX.md)
- [Support](../SUPPORT.md)
- [Security reporting](../SECURITY.md)
