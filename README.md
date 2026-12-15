# F-Droid Golden Configuration

Centralized, version-controlled source for authorized F-Droid repository
definitions.

## Security

Every repository in `data/repos.json` must carry its 64-character SHA-256
signing-certificate fingerprint. A fingerprint is only meaningful if it comes
from the official repository source or the F-Droid client's own display, and
is compared mechanically:

```bash
python3 scripts/generate_config.py --check "F-Droid Official=<fingerprint from the client>"
```

A mismatch exits `1`. Do not trust a fingerprint copied from chat, a blog or
another repository. The values committed here are configuration inputs, not
independent proof of identity.

## Deployment

1. Clone this repository.
2. Validate and render:
   ```bash
   python3 scripts/generate_config.py
   python3 scripts/generate_config.py --format markdown --output dist/repos.md
   ```
3. Add each URL in the F-Droid client (Settings → Repositories), then compare
   the fingerprint the client shows against `data/repos.json`.

## Script

```text
python3 scripts/generate_config.py [--data PATH] [--format text|json|markdown|urls]
                                  [--output PATH] [--tag TAG] [--check NAME=FINGERPRINT]
```

- Validates the schema: version, ISO date, https URLs, 64-hex fingerprints,
  tag lists, and no duplicate names or URLs.
- Normalizes fingerprints to uppercase and tags to sorted lowercase.
- `--output` writes atomically with `0600` permissions (parent directory `0700`).
- Exit codes: `0` success, `1` fingerprint mismatch, `2` usage or schema error.

## Testing

```bash
PYTHONPATH=scripts python3 -m unittest discover -s tests -v
```

## Integrity

`MANIFEST.sha256` records the SHA-256 of every tracked file except itself:

```bash
sha256sum -c MANIFEST.sha256
```
