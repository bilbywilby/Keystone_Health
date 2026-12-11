#!/usr/bin/env bash
set -euo pipefail

# Keystone Health Forensic Audit Engine: 7-Stage Termux Validation & Deploy
# Runs cleanly with Python 3.12+ stdlib; uses PyYAML/Pydantic/OpenPyXL if installed.

STRICT_SECRETS=0
INTEGRITY_MODE="--enforce"

for arg in "$@"; do
  case "$arg" in
    --strict) STRICT_SECRETS=1 ;;
    --dry-run) INTEGRITY_MODE="--dry-run" ;;
    *)
      echo "Unknown argument: $arg" >&2
      exit 2
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================================="
echo "   KEYSTONE HEALTH FORENSIC AUDIT ENGINE: TERMUX DEPLOY   "
echo "=========================================================="

# == 1. Secret Hygiene ==
if [[ -z "${KEYSTONE_PII_HMAC_KEY:-}" && -n "${PA_AUDIT_HMAC_SECRET:-}" ]]; then
  export KEYSTONE_PII_HMAC_KEY="$PA_AUDIT_HMAC_SECRET"
fi

if [[ -z "${KEYSTONE_PII_HMAC_KEY:-}" || -z "${KEYSTONE_PII_HMAC_SALT:-}" ]]; then
  if [[ "$STRICT_SECRETS" -eq 1 ]]; then
    echo "== 1. Secret Hygiene:          FAIL (KEYSTONE_PII_HMAC_KEY / KEYSTONE_PII_HMAC_SALT unset)" >&2
    exit 1
  fi
  # Ephemeral synthetic-fixture session material (not persisted, never logged)
  export KEYSTONE_PII_HMAC_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
  export KEYSTONE_PII_HMAC_SALT="$(python3 -c 'import secrets; print(secrets.token_hex(16))')"
  SECRET_SOURCE="ephemeral-synthetic-session"
else
  SECRET_SOURCE="environment"
fi

KEY_LEN="$(python3 -c 'import os; print(len(os.environ["KEYSTONE_PII_HMAC_KEY"].encode("utf-8")))')"
SALT_LEN="$(python3 -c 'import os; print(len(os.environ["KEYSTONE_PII_HMAC_SALT"].encode("utf-8")))')"
if [[ "$KEY_LEN" -lt 32 || "$SALT_LEN" -lt 16 ]]; then
  echo "== 1. Secret Hygiene:          FAIL (key=${KEY_LEN}B < 32B or salt=${SALT_LEN}B < 16B)" >&2
  exit 1
fi
echo "== 1. Secret Hygiene:          OK (${KEY_LEN}B key, ${SALT_LEN}B salt via ${SECRET_SOURCE})"

# == 2. Dependencies Check ==
DEP_SUMMARY="$(python3 - <<'PY'
import importlib.util, sys
if sys.version_info < (3, 12):
    raise SystemExit(f"Python >=3.12 required, found {sys.version}")
mods = []
for name, label in (("yaml", "PyYAML"), ("pydantic", "Pydantic"), ("openpyxl", "OpenPyXL")):
    status = "installed" if importlib.util.find_spec(name) else "stdlib-fallback"
    mods.append(f"{label}={status}")
print(f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} stdlib | " + ", ".join(mods))
PY
)"
echo "== 2. Dependencies Check:      OK (${DEP_SUMMARY})"

# == 3. 4-Zone Data Pond Engine ==
POND_OUT="$(python3 -m src.data_pond --input-dir fixtures/claims --data-root data)"
echo "== 3. 4-Zone Data Pond Engine: OK (${POND_OUT})"

# == 4. Orchestration Engine ==
python3 -m src.or_engine --input fixtures/claims/expired_contract_claim.json >/dev/null
EXP_OUT="$(python3 -m src.claims_registry_exporter --input fixtures/claims/*.json --export-dir data/export --scratch-dir data/scratch)"
echo "== 4. Orchestration Engine:    OK (${EXP_OUT})"

# == 5. Cryptographic Integrity ==
INT_OUT="$(python3 -m src.integrity_checker --manifest data/export/MANIFEST.sha256 ${INTEGRITY_MODE})"
echo "== 5. Cryptographic Integrity: OK (${INT_OUT})"

# == 6. Assertion Suites ==
TEST_OUT="$(python3 -m unittest discover -s tests 2>&1)"
TEST_SUMMARY="$(echo "$TEST_OUT" | grep -E '^(Ran [0-9]+ tests|OK)' | tr '\n' ' ' | xargs)"
echo "== 6. Assertion Suites:        OK (${TEST_SUMMARY})"

# == 7. Monorepo Graph Check ==
DAG_OUT="$(python3 -m src.dag_check --src-dir src --out-dir data/export --scratch-dir data/scratch)"
echo "== 7. Monorepo Graph Check:    OK (${DAG_OUT})"

echo "----------------------------------------------------------"
echo "FULL PIPELINE VALIDATION COMPLETE: All 7 stages passed."
echo "=========================================================="
