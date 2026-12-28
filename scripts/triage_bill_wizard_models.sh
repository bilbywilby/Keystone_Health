#!/usr/bin/env sh
# Read-only triage for the real BillWizardModels API (no manifest writes).
# Adapted for Keystone_Health repo layout (no root Gradle wrapper).

set -eu
umask 077

REPO_ROOT="${1:-$PWD}"
KH_LAYOUT="${KH_LAYOUT:-auto}"  # auto | flat | folded

# Support both repo layouts (Keystone_Health root and Keystone Health folded_sources).
MODEL_REL="keystone-health-ui/ui/v13/BillWizardModels.kt"
TEST_REL="keystone-health-ui/ui-tests/jvm/BillWizardModelsTest.kt"
case "$KH_LAYOUT" in
  auto)
    if [ ! -f "$REPO_ROOT/$MODEL_REL" ] && [ -f "$REPO_ROOT/folded_sources/Keystone_Health/$MODEL_REL" ]; then
      KH_LAYOUT="folded"
      MODEL_REL="folded_sources/Keystone_Health/$MODEL_REL"
      TEST_REL="folded_sources/Keystone_Health/$TEST_REL"
    else
      KH_LAYOUT="flat"
    fi
    ;;
  folded)
    MODEL_REL="folded_sources/Keystone_Health/$MODEL_REL"
    TEST_REL="folded_sources/Keystone_Health/$TEST_REL"
    ;;
  flat) ;;
  *) fail "invalid KH_LAYOUT=$KH_LAYOUT (expected auto|flat|folded)" ;;
esac

WORK_TMP="$(mktemp -d "${TMPDIR:-/tmp}/kh_triage.XXXXXX")"
cleanup() { rm -rf "$WORK_TMP"; }
trap cleanup EXIT INT TERM

fail() { printf 'FAIL: %s\n' "$1" >&2; exit 1; }
warn() { printf 'WARN: %s\n' "$1" >&2; }
ok() { printf 'OK: %s\n' "$1"; }

[ -d "$REPO_ROOT" ] || fail "repo not found: $REPO_ROOT"
[ ! -L "$REPO_ROOT" ] || fail "refusing symlinked repo root: $REPO_ROOT"

MODEL_PATH="$REPO_ROOT/$MODEL_REL"
TEST_PATH="$REPO_ROOT/$TEST_REL"

for p in "$MODEL_PATH" "$TEST_PATH"; do
  [ -e "$p" ] || fail "missing file: $p"
  [ ! -L "$p" ] || fail "refusing symlink: $p"
  [ -f "$p" ] || fail "not a regular file: $p"
done

printf 'Repo:   %s\n' "$REPO_ROOT"
printf 'Layout: %s\n' "$KH_LAYOUT"
printf 'Model:  %s\n' "$MODEL_PATH"
printf 'Test:   %s\n' "$TEST_PATH"

# 1) Verify real API symbols.
for sym in \
  "object BillWizardRouter" \
  "fun evaluate(" \
  "sealed interface WizardUiState" \
  "fun normalizeCptHint(" \
  "fun sanitizeClaimId("
do
  grep -qF "$sym" "$MODEL_PATH" || fail "missing expected symbol '$sym' in $MODEL_PATH"
done
ok "API symbols present"

# 2) Read-only MANIFEST.sha256 presence check (no rewrite).
MANIFEST_PATH="$REPO_ROOT/MANIFEST.sha256"
MANIFEST_BEFORE=""
if [ -e "$MANIFEST_PATH" ] || [ -L "$MANIFEST_PATH" ]; then
  [ ! -L "$MANIFEST_PATH" ] && [ -f "$MANIFEST_PATH" ] || fail "refusing symlink/non-regular MANIFEST.sha256"
  MANIFEST_BEFORE="$(sha256sum "$MANIFEST_PATH" | awk '{print $1}')"
  if grep -qF "  $MODEL_REL" "$MANIFEST_PATH"; then
    ok "manifest lists $MODEL_REL"
  else
    printf 'INFO: model path not listed in MANIFEST.sha256 (selective manifest ok): %s\n' "$MODEL_REL"
  fi
  if grep -qF "  $TEST_REL" "$MANIFEST_PATH"; then
    ok "manifest lists $TEST_REL"
  else
    printf 'INFO: test path not listed in MANIFEST.sha256 (selective manifest ok): %s\n' "$TEST_REL"
  fi
else
  warn "MANIFEST.sha256 not present at $MANIFEST_PATH"
fi

# 3) Optional Gradle test when a wrapper exists (real Android/JVM harness).
GRADLEW="$REPO_ROOT/gradlew"
if [ -x "$GRADLEW" ]; then
  AAPT2_OVERRIDE="${AAPT2_OVERRIDE:-/usr/local/bin/aapt2}"
  LOG_FILE="$WORK_TMP/gradle.log"
  set +e
  if [ -x "$AAPT2_OVERRIDE" ]; then
    (cd "$REPO_ROOT" && ./gradlew :app:testDebugUnitTest \
      --tests "com.keystone.health.ui.v13.BillWizardRouterEdgeCaseTest" \
      --console=plain "-Pandroid.aapt2FromMavenOverride=$AAPT2_OVERRIDE") >"$LOG_FILE" 2>&1
  else
    (cd "$REPO_ROOT" && ./gradlew :app:testDebugUnitTest \
      --tests "com.keystone.health.ui.v13.BillWizardRouterEdgeCaseTest" \
      --console=plain) >"$LOG_FILE" 2>&1
  fi
  RC=$?
  set -e
  tail -n 20 "$LOG_FILE"
  [ "$RC" -eq 0 ] || fail "Gradle test failed (exit=$RC)"
  ok "Gradle test passed"
else
  warn "no executable gradlew at repo root; skipped Gradle execution (use Android harness)"
fi

# 4) Confirm manifest untouched.
if [ -n "$MANIFEST_BEFORE" ]; then
  MANIFEST_AFTER="$(sha256sum "$MANIFEST_PATH" | awk '{print $1}')"
  [ "$MANIFEST_BEFORE" = "$MANIFEST_AFTER" ] || fail "MANIFEST.sha256 mutated unexpectedly"
  ok "MANIFEST.sha256 unchanged"
fi
