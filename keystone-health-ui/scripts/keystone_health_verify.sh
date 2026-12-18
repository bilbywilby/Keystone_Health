#!/usr/bin/env bash
# Deterministic Keystone Health repository verification gate.
#
# Runs the manifest check, the Python gate, the Gradle JVM unit tests and the
# APK alignment/checksum checks when their inputs exist. Optional GitHub
# Actions watch with WATCH_CI=1.
#
# Environment:
#   KEYSTONE_REPO_ROOT  repository checkout (default: current directory)
#   KEYSTONE_HEAVY=1    also assemble the release APK
#   WATCH_CI=1          poll and watch the workflow run for HEAD
set -euo pipefail
umask 077

REPO_ROOT="${KEYSTONE_REPO_ROOT:-$PWD}"
TMP_BASE="${TMPDIR:-${PREFIX:-/tmp}}"
mkdir -p "$TMP_BASE"
chmod 0700 "$TMP_BASE"

RUN_DIR="$(mktemp -d "$TMP_BASE/keystone-run.XXXXXX")"
chmod 0700 "$RUN_DIR"
LOG_FILE="$RUN_DIR/verification.log"
: > "$LOG_FILE"
chmod 0600 "$LOG_FILE"

cleanup() {
    rm -rf "$RUN_DIR"
}
trap cleanup EXIT

log() {
    printf '%s %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*" | tee -a "$LOG_FILE"
}

if [ -L "$REPO_ROOT" ] || [ ! -d "$REPO_ROOT" ]; then
    log "ERROR: invalid or symlink REPO_ROOT: $REPO_ROOT"
    exit 1
fi
cd "$REPO_ROOT"
log "Starting keystone-health repository checks in $REPO_ROOT"

# 1. Manifest verification (LC_ALL=C)
if [ -L "MANIFEST.sha256" ] || [ ! -f "MANIFEST.sha256" ]; then
    log "ERROR: MANIFEST.sha256 missing or a symlink in $REPO_ROOT"
    exit 1
fi
chmod 0600 "MANIFEST.sha256"
LC_ALL=C sha256sum -c MANIFEST.sha256 --quiet | tee -a "$LOG_FILE"
log "manifest OK ($(wc -l < MANIFEST.sha256) entries)"

# 2. Python gate (AST/compile + unit tests)
bash mini_app/run_repro.sh 2>&1 | tee -a "$LOG_FILE" | tail -3
log "REPRO_OK"

# 3. Safety linters: after the AST/secret/schema checks and before any
# packaging or export step.
python3 scripts/legal_language.py . 2>&1 | tee -a "$LOG_FILE"
python3 scripts/disclosure_control.py . 2>&1 | tee -a "$LOG_FILE"

# 4. Kotlin / Gradle checks when the project is present
if [ -x "./gradlew" ] && [ -f "app/build.gradle" ]; then
    if [ "${KEYSTONE_HEAVY:-0}" = "1" ]; then
        ./gradlew testDebugUnitTest :app:assembleRelease 2>&1 | tee -a "$LOG_FILE" | tail -3
    else
        ./gradlew testDebugUnitTest 2>&1 | tee -a "$LOG_FILE" | tail -3
    fi
    if [ -f "scripts/zipalign_arm64.py" ] && [ -f "build/aligned-101.apk" ]; then
        python3 scripts/zipalign_arm64.py -c -p 4 build/aligned-101.apk | tee -a "$LOG_FILE"
    fi
    if [ -f "SHA256SUMS.txt" ]; then
        chmod 0600 "SHA256SUMS.txt"
        sha256sum -c SHA256SUMS.txt | tee -a "$LOG_FILE"
    fi
fi

# 5. Optional GitHub Actions watch
if [ "${WATCH_CI:-0}" = "1" ] && command -v gh >/dev/null 2>&1; then
    sha="$(git rev-parse HEAD)"
    run_id=""
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        run_id="$(gh run list --commit "$sha" --json databaseId --jq '.[0].databaseId // empty' 2>/dev/null || true)"
        [ -n "$run_id" ] && break
        sleep 3
    done
    if [ -z "$run_id" ]; then
        log "ERROR: workflow run not registered for commit $sha"
        exit 1
    fi
    if ! gh run watch --exit-status "$run_id" | tee -a "$LOG_FILE"; then
        gh run view "$run_id" --log-failed | tail -n 60 | tee -a "$LOG_FILE"
        exit 1
    fi
fi

log "All checks completed cleanly"
