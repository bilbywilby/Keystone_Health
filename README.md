# Keystone Health

**Keystone Health** is an open-source, privacy-first toolkit that helps Pennsylvania patients and advocates understand medical bills, insurance denials, and appeal deadlines. It combines a plain-language guide with audit tools that check claims against public rules (statutes, coverage rules, and pricing references) — with no accounts, no tracking, and no real patient data required.

> **Informational only — not medical or legal advice.** Keystone Health explains options and cites public sources; it does not decide outcomes or replace a qualified professional.

## What you can do

- **Audit a claim** — flag common issues (time-barred debt, balance-billing/No Surprises Act, 501(r) financial-assistance signals, pricing/MPFS checks, CARC/denial patterns).
- **Track deadlines** — see appeal and grievance windows with clear, sourced timelines.
- **Generate letters & checklists** — dispute/appeal/financial-assistance templates you can review and send yourself.
- **Use on-device tools** — Android (Material 3) UI and mini-apps designed to work with synthetic/test data and keep sensitive data local.

## Android app (Material 3)

The Compose app (`keystone-health-ui/`) is at **v1.2.0** and its v13 hub now includes ten research/audit add-ons:

- Rate Filing Explorer · Hospital Price Transparency (MRF) Lookup · Findings Triage Inbox · No Surprises Act IDR Navigator · FAP Policy Atlas
- Case Timeline Loom · Research Notebook · Compliance Radar · Outcome Analytics · Payer Complaint Tracker

## Quick start

### Download a release (recommended for most users)

Use the safe download/unpack helper (verifies checksum, blocks zip-slip):

```sh
# Download + verify + unpack a release archive
scripts/download_and_unpack.sh \
  --url "https://github.com/bilbywilby/Keystone_Health/releases/download/vX.Y.Z/<asset>.zip" \
  --sha256 <asset>.zip.sha256 \
  --out ./keystone-release
```

Or unpack a file you already downloaded:

```sh
scripts/download_and_unpack.sh --file ./<asset>.zip --sha256 <sha256-or-file> --out ./keystone-release
```

See [`docs/GETTING_STARTED.md`](docs/GETTING_STARTED.md) for step-by-step setup, [`docs/DOWNLOAD.md`](docs/DOWNLOAD.md) for safe download/verify, and [`docs/PUBLIC_TESTING.md`](docs/PUBLIC_TESTING.md) for the test APK.

### Run the Python audit engine (developers)

```sh
python3 -m pip install -r requirements-ci.txt
make check   # manifest verify + Python tests + script self-tests
# or: PYTHONPATH=. python3 -m pytest -q tests
```

### Build the Android app (Material 3)

Requires JDK 17 and an Android SDK (build-tools 36, platform 36). The project uses the Gradle wrapper (**Gradle 9.9.4**) with **AGP 9.5.0** (built-in Kotlin) and Chaquopy 17.2.0 (Python 3.12):

```sh
cd keystone-health-ui
./gradlew :app:assembleDebug          # debug APK
./gradlew :app:testDebugUnitTest      # JVM unit tests (313 tests)
```

On Termux/arm64, add the aarch64 AAPT2 override:

```sh
./gradlew :app:assembleDebug -Pandroid.aapt2FromMavenOverride="$PREFIX/bin/aapt2"
```

The debug APK is written to `keystone-health-ui/app/build/outputs/apk/debug/app-debug.apk`.

### Build / verify the Kotlin contract

```sh
kotlinc $(find core verify -name '*.kt') -include-runtime -d verify.jar
java -jar verify.jar
```

## Privacy & safety

- **Never commit or share real member data.** Use synthetic fixtures only (salts/keys/keystores stay out of git).
- The audit path is designed to be **network-free**.
- Outputs are **informational, not legal/medical advice** — verify with the cited source before acting.

## Project layout (monorepo)

This repository folds several Keystone projects (each keeps its own history/build):

| Area | Path | What it is |
| --- | --- | --- |
| Domain contract | `core/domain/`, `core/data/` | Pure-JVM PA Medicaid/region/denial types & rules |
| Audit engine (Python) | `src/med_audit/`, `tests/`, `config/` | Zero-dependency forensic audit engine, HMAC-SHA256 PII sanitizer, 9 rule handlers, Project BLACKBOX, and Husky Web App |
| Android app | `keystone-health-ui/` | Material 3 audit UI (Compose) + `PaAuditBridgeRepository` / `AuditViewModel` |
| Mini apps | `keystone-mini-apps/` | Signed AntiGem patient-workflow mini apps |
| Data / references | `data/reference/`, `data/sample_*` | 67 PA counties (RA1–RA9 + FIPS), MPFS CPT benchmarks, CARC/RARC codes, 2026 FPL thresholds, PA/Federal portals |
| Folded sources | `keystone_health_beta/`, `Pennsylvania_Health_Insurance_*`, etc. | Folded source repos (see tree) |
| Scripts | `scripts/` | `antigravity_expand.sh`, `verify_manifest.py`, `regen_manifest.py`, download/unpack, release helpers |

More: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/INDEX.md`](docs/INDEX.md) · [`docs/FORENSIC_AUDIT_ENGINE.md`](docs/FORENSIC_AUDIT_ENGINE.md)

## Quick Start (Forensic Audit Engine & Web App)

```bash
# One-stop verification, capability map, and live demos
sh scripts/antigravity_expand.sh .

# Launch the interactive Web App (http://127.0.0.1:8765)
python3 run_app.py --port 8765

# Run headless Markdown audit or Project BLACKBOX reconstruction
python3 run_app.py --cli data/sample_cases.json --format markdown
python3 run_app.py --blackbox data/sample_blackbox_timeline.json
```

## Documentation

- [Getting started](docs/GETTING_STARTED.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Public testing / APK](docs/PUBLIC_TESTING.md)
- [Source recovery notes](docs/SOURCE_RECOVERY.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)
- [Support](SUPPORT.md)
- [Changelog](CHANGELOG.md)

## Contributing & support

- Please read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).
- For help, see [SUPPORT.md](SUPPORT.md). **Security issues:** follow [SECURITY.md](SECURITY.md) (private report — never post real member data).

## License

[MIT](LICENSE) © 2026 Bilbywilby. Keystone Health is independent, community-maintained, and not affiliated with any insurer, hospital, or government agency.
