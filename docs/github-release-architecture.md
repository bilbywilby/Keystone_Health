# GitHub Release Pipeline Architecture

Verified local pipeline for staging, checksumming and publishing Keystone
Health release assets.

## Layout

```text
.github/workflows/
  release-pipeline.yml         # CI: build, stage, verify, gated publish
docs/
  github-release-architecture.md
  markdown-summary.md
scripts/release_pipeline/
  release_orchestrator.sh      # dispatch, manifest verification, per-target logs
  stage_release_assets.sh      # artifact + Git bundle + MANIFEST.sha256 staging
  fetch_and_verify.sh          # verify MANIFEST, then unpack by file type
  archive_handlers/
    apk.sh
    git_bundle.sh
    tar_zst.sh
  render_steam_vdf.sh          # tag-scoped SteamPipe app_build.vdf (0600)
  verify_release_assets.sh     # fixture tests for the verify/unpack path
  targets/
    fdroid.sh
    github.sh
    internet_archive.sh
    annas_archive.sh
    twitch.sh
    steam.sh
    epic.sh
```

## Design boundaries

- **One verified artifact per run.** `release_orchestrator.sh` writes
  `manifests/release.sha256`, runs `sha256sum -c` before any target, and gives
  each target its own `0600` log plus a row in `summary.tsv`
  (`target`, `status`, `exit_code`, `duration_s`, `log_file`).
- **Staging is outside the working tree.** `RELEASE_STAGE_ROOT` (default
  `${TMPDIR:-/tmp}/release_pipeline`) holds per-tag state; directories are
  `0700` and files `0600` under `umask 077`.
- **Targets are isolated.** A failure in one adapter is recorded and the loop
  continues unless `--stop-on-error` is set; the process exits non-zero if any
  target failed.
- **Unpacking is type-based, not target-based.** `fetch_and_verify.sh` accepts
  `--tag`, `--artifact`, `--dest`, `--targets` and `--dry-run`. It verifies the
  manifest first, refuses a non-empty destination, and dispatches to
  `archive_handlers/*.sh` (APK/ZIP, Git bundle, `.tar.zst`) or copies a plain
  file. Handlers never execute contents.
- **A bundle is verified in a repository context.** `git_bundle.sh` creates an
  isolated bare repository and runs `git bundle verify` there; it never runs
  `git bundle verify` in an arbitrary download folder.
- **Secrets stay in the environment.** Steam/Epic adapters reference
  `EPIC_CLIENT_SECRET` by name (`-ClientSecretEnvVar`); Steam passwords are
  refused on argv. No token is written to logs or config files.
- **Steam/Epic staging is separate from caches.** `ContentRoot`/`BuildRoot` and
  `BuildOutput`/`CloudDir` are distinct directories.
- **Gated live publication.** Live uploads require a version tag (`v*`) and the
  protected `release-live` GitHub Actions environment with reviewers.

## Known limits

- Live adapters need their vendor CLIs and credentials (`fdroid`, `gh`, `ia`,
  `steamcmd`, Epic BuildPatchTool); only dry-run paths are exercised locally.
- A GitHub release APK needs an explicit signing decision; F-Droid signs its
  own builds. The CI workflow refuses to publish an unsigned APK.
- PA Medicaid/CHIP/Keystone regulatory content stays `verified = false` until
  primary sources are recorded.
