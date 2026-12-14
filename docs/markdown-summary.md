# Keystone Health Release Pipeline -- Summary

A self-contained overview of the release, verification and publishing
tooling in this repository.

## Components

| Path | Role |
|---|---|
| `scripts/release_pipeline/release_orchestrator.sh` | Runs one target adapter per release channel, verifies the artifact manifest first, isolates logs, and records `summary.tsv`. |
| `scripts/release_pipeline/targets/*.sh` | Per-channel adapters: F-Droid, GitHub Releases, Internet Archive, Anna's Archive, Twitch, Steam, Epic. |
| `scripts/release_pipeline/stage_release_assets.sh` | Stages the artifact, a full Git bundle and a deterministic `MANIFEST.sha256`, then verifies them. |
| `scripts/release_pipeline/fetch_and_verify.sh` | Verifies `MANIFEST.sha256` and unpacks by file type through `archive_handlers/`. |
| `scripts/release_pipeline/archive_handlers/` | `apk.sh` (ZIP), `git_bundle.sh` (bare-repo verify), `tar_zst.sh`. |
| `scripts/release_pipeline/render_steam_vdf.sh` | Renders a tag-scoped SteamPipe `app_build.vdf` at `0600`. |
| `scripts/release_pipeline/verify_release_assets.sh` | Fixture tests for the verify/unpack path (7 checks). |
| `.github/workflows/release-pipeline.yml` | CI build, staging, verification and gated publication. |
| `docs/github-release-architecture.md` | Layout and boundary details. |

## Flow

1. **Build** the release APK from the tagged commit.
2. **Sign** it when keystore secrets are configured; otherwise the artifact is
   marked unsigned and cannot be published.
3. **Stage** the artifact, a Git bundle and `MANIFEST.sha256` under
   `RELEASE_STAGE_ROOT` with `0700`/`0600` permissions.
4. **Verify** the manifest once, then run the orchestrator in dry-run mode.
5. **Publish** only from the protected `release-live` environment, after
   downloading the exact verified artifact from the build job.

## Security controls

- SHA-256 verification before every upload and after every download.
- No artifact is rebuilt in the publish job; it is handed off with
  `actions/upload-artifact` / `download-artifact`.
- Credentials come from environment secrets; Epic's client secret is
  referenced by variable name, never written to disk or argv.
- Tags are validated (`^v[0-9][A-Za-z0-9._-]*$`) before being used in paths.
- Archive contents are never executed.

## Usage

```sh
# Stage a release set (artifact + bundle + manifest)
scripts/release_pipeline/stage_release_assets.sh "$PWD" v0.2.0-beta.1 /path/app.apk

# Dry-run every channel
RELEASE_STAGE_ROOT=/tmp/release_pipeline \
  scripts/release_pipeline/release_orchestrator.sh \
  --tag v0.2.0-beta.1 --artifact /path/app.apk --dry-run

# Verify and inspect an archive
scripts/release_pipeline/fetch_and_verify.sh \
  --tag v0.2.0-beta.1 --artifact /path/app.apk --dest /tmp/unpacked --dry-run

# Run the fixture tests
scripts/release_pipeline/verify_release_assets.sh
```

## User guide notes

- Always run `sha256sum -c MANIFEST.sha256` before opening anything.
- Cloning a Git bundle only works when it records `HEAD`; these bundles use
  `--all`.
- On macOS, `tar --zstd` may be unsupported: use `zstd -dc file.tar.zst | tar -xf -`.
- Keep the original downloaded filenames or checksum verification will fail.
- An APK checksum proves the bytes; `apksigner verify --print-certs` proves the
  signer.

## R&D / design notes

- The Glass Prism direction works best as the audit lens: no blending before
  verification, separate views per channel, human-readable status alongside
  exit codes and log paths.
- Spectral status colors must always be paired with an icon and label, and
  real blur should be avoided on API < 31 hardware.
- Pending decisions: canonical claim/appeal/provider models, PA statutory
  timelines and forum (DHS Bureau of Hearings and Appeals), CHIP cost-sharing
  by tier, Keystone East/West county assignments, and counsel review of the
  de-identification policy.
- PA-specific rules remain `verified = false` until source URLs, quotes and
  effective dates are recorded.
