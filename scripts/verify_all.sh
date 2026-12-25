#!/bin/sh
# Compile and run every Keystone M3 JVM harness.
# Usage: scripts/verify_all.sh
set -eu
umask 077

PROJECT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
SCRATCH_DIR="${TMPDIR:-${PREFIX:-/tmp}}/keystone_m3_verify"
mkdir -p "${SCRATCH_DIR}"
chmod 0700 "${SCRATCH_DIR}"

failures=0

compile_and_run() {
    name="$1"
    entry_class="$2"
    shift 2
    jar="${SCRATCH_DIR}/${name}.jar"
    echo "== ${name} =="
    if ! kotlinc "$@" -include-runtime -d "${jar}"; then
        echo "COMPILE FAILED: ${name}" >&2
        failures=$((failures + 1))
        return 0
    fi
    chmod 0600 "${jar}"

    available_classes="$(
        jar tf "${jar}" |
            grep 'Kt\.class$' |
            grep -v '\$' |
            sed 's/\.class$//; s/\//./g' |
            LC_ALL=C sort -u
    )"
    if ! printf '%s\n' "${available_classes}" | grep -Fxq "${entry_class}"; then
        echo "ENTRY CLASS NOT FOUND: ${entry_class}" >&2
        printf 'Candidate Kt classes:\n%s\n' "${available_classes}" >&2
        failures=$((failures + 1))
        return 0
    fi

    echo "entry: ${entry_class}"
    if ! java -cp "${jar}" "${entry_class}"; then
        echo "HARNESS FAILED: ${name}" >&2
        failures=$((failures + 1))
    fi
}

cd "${PROJECT_DIR}"

compile_and_run domain verify.MainKt \
    $(find core/domain core/data/pa_medicaid verify -name '*.kt' | sort)

compile_and_run privacy verify.PrivacyMainKt \
    $(find core/privacy privacy_verify -name '*.kt' | sort)

compile_and_run appeals verify.AppealsMainKt \
    $(find core/data/model feature/appeals appeals_verify -name '*.kt' | sort)

compile_and_run claims verify.ClaimsMainKt \
    $(find core/data/model feature/claims claims_verify -name '*.kt' | sort)

compile_and_run providers verify.ProvidersMainKt \
    $(find core/data/model feature/providers providers_verify -name '*.kt' | sort)

compile_and_run ledger com.keystone.health.feature.ledger.LedgerMainKt \
    $(find feature/ledger ledger_verify -name '*.kt' | sort)

compile_and_run audit verify.AuditMainKt \
    $(find feature/audit audit_verify -name '*.kt' | sort)

compile_and_run parity verify.ParityMainKt \
    $(find feature/parity parity_verify core/domain -name '*.kt' | sort)

if [ "${failures}" -ne 0 ]; then
    echo "${failures} harness(es) failed; artifacts kept in ${SCRATCH_DIR}" >&2
    exit 1
fi

rm -rf "${SCRATCH_DIR}"
echo "All harnesses passed"
