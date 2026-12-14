#!/usr/bin/env bash
# Modular release orchestrator. Target adapters live in ./targets/<name>.sh
# and define run_target_<name>(tag, artifact, sha256, dry_run).
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGETS_DIR="${SCRIPT_DIR}/targets"
KNOWN_TARGETS=" fdroid github internet_archive annas_archive twitch steam epic "

TAG=""
ARTIFACT=""
TARGETS_CSV="fdroid,github,internet_archive,annas_archive,twitch,steam,epic"
DRY_RUN=0
CONTINUE_ON_ERROR=1

usage() {
  cat <<'USAGE'
Usage: release_orchestrator.sh --tag <release_tag> --artifact <path> [options]

Options:
  --tag <tag>        Release tag or version identifier (required)
  --artifact <path>  Path to the release artifact file (required)
  --targets <csv>    Comma-separated targets (default: all)
  --dry-run          Simulate execution without mutating remote targets
  --stop-on-error    Abort remaining targets if one fails
  -h, --help         Show this help text
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --tag)
      [ "$#" -ge 2 ] || { echo "--tag needs a value" >&2; exit 2; }
      TAG="$2"; shift 2 ;;
    --artifact)
      [ "$#" -ge 2 ] || { echo "--artifact needs a value" >&2; exit 2; }
      ARTIFACT="$2"; shift 2 ;;
    --targets)
      [ "$#" -ge 2 ] || { echo "--targets needs a value" >&2; exit 2; }
      TARGETS_CSV="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --stop-on-error) CONTINUE_ON_ERROR=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "${TAG}" ] || [ -z "${ARTIFACT}" ]; then
  usage >&2
  exit 2
fi

# Tag becomes a path component: restrict it hard.
case "${TAG}" in
  .*|*[!A-Za-z0-9._-]*) echo "Invalid tag: ${TAG}" >&2; exit 2 ;;
esac

[ -f "${ARTIFACT}" ] || { echo "Artifact not found: ${ARTIFACT}" >&2; exit 1; }
[ ! -L "${ARTIFACT}" ] || { echo "Artifact is a symlink: ${ARTIFACT}" >&2; exit 1; }
[ ! -L "${TARGETS_DIR}" ] || { echo "Targets dir is a symlink: ${TARGETS_DIR}" >&2; exit 1; }

STAGE_ROOT="${RELEASE_STAGE_ROOT:-${TMPDIR:-/tmp}/release_pipeline}"
STAGE_DIR="${STAGE_ROOT}/${TAG}"
MANIFEST_DIR="${STAGE_DIR}/manifests"
LOGS_DIR="${STAGE_DIR}/logs"
SUMMARY_FILE="${STAGE_DIR}/summary.tsv"
mkdir -p "${MANIFEST_DIR}" "${LOGS_DIR}"
[ ! -L "${STAGE_ROOT}" ] || { echo "Stage root is a symlink: ${STAGE_ROOT}" >&2; exit 1; }
chmod 0700 "${STAGE_ROOT}" "${STAGE_DIR}" "${MANIFEST_DIR}" "${LOGS_DIR}"

write_atomic_0600() {
  local dest="$1"
  local tmp
  tmp="$(mktemp "${dest}.tmp.XXXXXX")"
  cat >"${tmp}"
  chmod 0600 "${tmp}"
  mv -f "${tmp}" "${dest}"
}

ARTIFACT_DIR="$(dirname "${ARTIFACT}")"
ARTIFACT_NAME="$(basename "${ARTIFACT}")"
SHA256_VAL="$(
  cd "${ARTIFACT_DIR}"
  sha256sum "${ARTIFACT_NAME}" | awk '{print $1}'
)"
printf '%s  %s\n' "${SHA256_VAL}" "${ARTIFACT_NAME}" |
  write_atomic_0600 "${MANIFEST_DIR}/release.sha256"

# Verify the artifact against the manifest before any adapter runs.
if ! (cd "${ARTIFACT_DIR}" && sha256sum -c "${MANIFEST_DIR}/release.sha256"); then
  echo "Artifact does not match its SHA-256 manifest" >&2
  exit 1
fi

printf 'target\tstatus\texit_code\tduration_s\tlog_file\n' |
  write_atomic_0600 "${SUMMARY_FILE}"

# Adapters receive the verified manifest path so checksum sidecars ship with
# the artifact on every channel.
export RELEASE_MANIFEST="${MANIFEST_DIR}/release.sha256"
export RELEASE_STAGE_DIR="${STAGE_DIR}"

OVERALL_RC=0
IFS=',' read -r -a TARGET_LIST <<<"${TARGETS_CSV}"
SEEN=""
for raw_target in "${TARGET_LIST[@]}"; do
  target="${raw_target//[[:space:]]/}"
  [ -z "${target}" ] && continue
  case "${KNOWN_TARGETS}" in
    *" ${target} "*) ;;
    *) echo "Unknown target: ${target}" >&2; exit 2 ;;
  esac
  case ",${SEEN}," in
    *",${target},"*) continue ;;
  esac
  SEEN="${SEEN:+${SEEN},}${target}"

  module_path="${TARGETS_DIR}/${target}.sh"
  log_path="${LOGS_DIR}/${target}.log"
  func_name="run_target_${target}"

  if [ -L "${module_path}" ] || [ ! -f "${module_path}" ]; then
    printf '%s\tMISSING_MODULE\t1\t0\t%s\n' "${target}" "${log_path}" >>"${SUMMARY_FILE}"
    OVERALL_RC=1
    if [ "${CONTINUE_ON_ERROR}" -eq 0 ]; then break; fi
    continue
  fi

  # shellcheck disable=SC1090
  source "${module_path}"
  if ! declare -F "${func_name}" >/dev/null; then
    printf '%s\tMISSING_FUNCTION\t1\t0\t%s\n' "${target}" "${log_path}" >>"${SUMMARY_FILE}"
    OVERALL_RC=1
    if [ "${CONTINUE_ON_ERROR}" -eq 0 ]; then break; fi
    continue
  fi

  started="${SECONDS}"
  set +e
  "${func_name}" "${TAG}" "${ARTIFACT}" "${SHA256_VAL}" "${DRY_RUN}" >"${log_path}" 2>&1
  rc=$?
  set -e
  chmod 0600 "${log_path}"
  duration=$((SECONDS - started))

  if [ "${rc}" -eq 0 ]; then
    printf '%s\tOK\t0\t%d\t%s\n' "${target}" "${duration}" "${log_path}" >>"${SUMMARY_FILE}"
  else
    printf '%s\tFAIL\t%d\t%d\t%s\n' "${target}" "${rc}" "${duration}" "${log_path}" >>"${SUMMARY_FILE}"
    OVERALL_RC=1
    if [ "${CONTINUE_ON_ERROR}" -eq 0 ]; then break; fi
  fi
done

cat "${SUMMARY_FILE}"
exit "${OVERALL_RC}"
