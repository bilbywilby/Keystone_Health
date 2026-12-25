# Download & verify

Use the safe helper to download or unpack Keystone Health release assets. It verifies SHA-256 (when provided) and blocks unsafe archive paths (zip-slip/traversal, symlinks/links).

> Use synthetic/test data only. Do not put real member data into issues or uploads.

## Download + verify + unpack (recommended)

```sh
scripts/download_and_unpack.sh \
  --url "https://github.com/bilbywilby/Keystone_Health/releases/download/vX.Y.Z/<asset>.zip" \
  --sha256 <asset>.zip.sha256 \
  --out ./keystone-release
```

## Unpack a file you already have

```sh
scripts/download_and_unpack.sh --file ./<asset>.zip --sha256 <sha256-or-file> --out ./keystone-release
```

If `<asset>.zip.sha256` is next to the archive, the helper auto-detects it.

## Inspect before writing (dry-run)

```sh
scripts/download_and_unpack.sh --file ./<asset>.zip --sha256 <sha256-or-file> --list
```

## Notes

- Supports `.zip` and tar archives (`.tar.gz`, `.tgz`, `.tar.bz2`, `.tar.xz`, `.tar`).
- `--out` must be empty unless you pass `--force`.
- For downloads: uses `curl` (with resume/retry) or `wget`.
- Requires `python3`.

## Verify repository integrity (source checkout)

```sh
python3 scripts/verify_manifest.py .
# Expected: OK: <N> tracked files verified against MANIFEST.sha256
```
