#!/usr/bin/env bash
set -euo pipefail
umask 077

export LC_ALL=C
export LANG=C

MODE="verify"
MANIFEST_NAME="MANIFEST.sha256"

usage() {
  cat <<'EOF'
Usage: gate_dispute_packet.sh [--verify | --write-manifest] [--manifest NAME]
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --verify) MODE="verify"; shift ;;
    --write-manifest) MODE="write"; shift ;;
    --manifest)
      [ "$#" -ge 2 ] || { echo "ERROR: --manifest requires an argument" >&2; exit 2; }
      MANIFEST_NAME="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
REPO_ROOT="$(git -C "$SCRIPT_DIR" rev-parse --show-toplevel 2>/dev/null || printf '%s\n' "$(cd "$SCRIPT_DIR/.." && pwd -P)")"
cd "$REPO_ROOT"

command -v python3 >/dev/null 2>&1 || { echo "ERROR: python3 not found" >&2; exit 127; }
command -v sha256sum >/dev/null 2>&1 || { echo "ERROR: sha256sum not found" >&2; exit 127; }

TARGETS=(
  "src/med_audit/dispute_packet_validator.py"
  "src/med_audit/dispute_packet.py"
  "tests/test_dispute_packet_validator.py"
  "tests/test_dispute_packet_compiler.py"
)

for f in "${TARGETS[@]}"; do
  [ -e "$f" ] || { echo "ERROR: missing required file: $f" >&2; exit 1; }
  [ -L "$f" ] && { echo "ERROR: refusing symlink target: $f" >&2; exit 1; }
  [ -f "$f" ] || { echo "ERROR: not a regular file: $f" >&2; exit 1; }
done

# 1. AST stdlib purity & syntax check on validator and unit test modules
python3 - <<'PY'
import ast
import sys

stdlib_modules = getattr(sys, "stdlib_module_names", frozenset())
allowed_extra = frozenset({
    "dispute_packet_validator",
    "med_audit",
    "med_audit.dispute_packet_validator",
})

for path in ("src/med_audit/dispute_packet_validator.py", "src/med_audit/dispute_packet.py", "tests/test_dispute_packet_validator.py", "tests/test_dispute_packet_compiler.py"):
    with open(path, "r", encoding="utf-8") as fh:
        source = fh.read()
    tree = ast.parse(source, filename=path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", 1)[0]
                full = alias.name
                if root not in stdlib_modules and full not in allowed_extra and root not in allowed_extra:
                    print(f"ERROR: non-stdlib import {alias.name} in {path}", file=sys.stderr)
                    sys.exit(1)
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".", 1)[0]
            mod = node.module
            if node.level == 0 and root not in stdlib_modules and mod not in allowed_extra and root not in allowed_extra:
                print(f"ERROR: non-stdlib import from {node.module} in {path}", file=sys.stderr)
                sys.exit(1)
print("AST_CHECK: OK")
PY

# 2. Run unittest suite
python3 -m unittest tests.test_dispute_packet_validator tests.test_dispute_packet_compiler tests.test_dispute_packet_gfe tests.test_dispute_packet_pii_guard tests.test_dispute_packet_cas_checklist tests.test_dispute_packet_cas_integration tests.test_end_to_end_gfe_835_packet tests.test_dispute_packet_from_audit_gfe tests.test_dispute_packet_multiline_bundle tests.test_emit_dispute_packet_cli tests.test_emit_dispute_packet_edge_cases tests.test_compile_ncci_wiring tests.test_emit_dispute_packet_ncci_cli tests.test_bundle_ncci_and_signing tests.test_attestation_hardening tests.test_optional_integration_noop tests.test_api_parity_contracts tests.test_ncci_db_missing_contract tests.test_ncci_ingest_verify_scripts tests.test_manifest_signature_cli tests.test_drift_ledger_hardening tests.test_adversarial_edges tests.test_verify_bundle_script tests.test_cover_ncci_status tests.test_seed_fixture_parity tests.test_verify_rvu26a_gpci tests.test_gfe_variance tests.test_gfe_adapters tests.test_gfe_835_cas tests.test_gfe_drift_cli tests.test_ncci_ptp tests.test_backlog_four_pillars -v

# 3. Generate or verify MANIFEST.sha256
[ -L "$MANIFEST_NAME" ] && { echo "ERROR: refusing symlink manifest: $MANIFEST_NAME" >&2; exit 1; }

if [ "$MODE" = "write" ]; then
  python3 scripts/regen_manifest.py .
  chmod 0600 "$MANIFEST_NAME" 2>/dev/null || true
  echo "MANIFEST_WRITE: OK ($MANIFEST_NAME)"
else
  [ -f "$MANIFEST_NAME" ] || { echo "ERROR: missing $MANIFEST_NAME" >&2; exit 1; }
  python3 scripts/verify_manifest.py
  echo "MANIFEST_VERIFY: OK ($MANIFEST_NAME)"
fi

echo "GATE_OK: AST purity + unittest + MANIFEST.sha256 verified"
