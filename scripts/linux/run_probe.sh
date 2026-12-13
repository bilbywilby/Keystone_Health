#!/usr/bin/env bash
# Probe one or more URLs and inspect Cache-Control on reachable responses.
#
# Exit codes: 0 pass, 1 unreachable/timeout/cache failure, 2 HTTP error,
#             3 TLS certificate error, 64 usage, 70 internal error.
set -euo pipefail

PROBE_SCRIPT="${PROBE_SCRIPT:-$(dirname "$0")/tls_probe.py}"
REQUIRE_CACHE_CONTROL="${REQUIRE_CACHE_CONTROL:-1}"
EXPECT_CACHE_CONTROL="${EXPECT_CACHE_CONTROL:-}"
PROBE_TIMEOUT_SECONDS="${PROBE_TIMEOUT_SECONDS:-30}"

EX_USAGE=64
EX_SOFTWARE=70

usage() {
  printf 'usage: %s [--file <path>] [url ...]\n' "$0" >&2
  exit "$EX_USAGE"
}

if ! command -v timeout >/dev/null 2>&1; then
  printf 'timeout utility not found\n' >&2
  exit 70
fi

if [ ! -r "$PROBE_SCRIPT" ]; then
  printf 'probe script not readable: %s\n' "$PROBE_SCRIPT" >&2
  exit 1
fi

URL_FILE=""
URLS=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --file)
      [ "$#" -ge 2 ] || usage
      URL_FILE="$2"
      shift 2
      ;;
    --)
      shift
      while [ "$#" -gt 0 ]; do URLS+=("$1"); shift; done
      ;;
    -h|--help)
      usage
      ;;
    -*)
      usage
      ;;
    *)
      URLS+=("$1")
      shift
      ;;
  esac
done

read_urls() {
  while IFS= read -r line || [ -n "$line" ]; do
    trimmed="${line#"${line%%[![:space:]]*}"}"
    trimmed="${trimmed%"${trimmed##*[![:space:]]}"}"
    [ -z "$trimmed" ] && continue
    case "$trimmed" in \#*) continue ;; esac
    URLS+=("$trimmed")
  done
}

if [ -n "$URL_FILE" ]; then
  [ -r "$URL_FILE" ] || { printf 'url file not readable: %s\n' "$URL_FILE" >&2; exit 1; }
  read_urls < "$URL_FILE"
elif [ "${#URLS[@]}" -eq 0 ] && [ ! -t 0 ]; then
  read_urls
fi

[ "${#URLS[@]}" -gt 0 ] || usage

OVERALL_RC=0
TOTAL=0
OK_COUNT=0
FAIL_COUNT=0

for target_url in "${URLS[@]}"; do
  TOTAL=$((TOTAL + 1))

  set +e
  JSON_LINE="$(timeout "$PROBE_TIMEOUT_SECONDS" python3 "$PROBE_SCRIPT" "$target_url")"
  RC="$?"
  set -e

  [ -n "$JSON_LINE" ] && printf '%s\n' "$JSON_LINE" >&2

  case "$RC" in
    0)
      CC_VAL="$(printf '%s\n' "$JSON_LINE" | python3 -c '
import json, sys
raw = sys.stdin.read().strip()
try:
    data = json.loads(raw) if raw else {}
except Exception:
    sys.exit(1)
cc = data.get("cache_control")
sys.stdout.write(cc if isinstance(cc, str) else "")
')"
      CC_RC=$?
      if [ "$CC_RC" -ne 0 ]; then
        printf 'PROBE_CACHE_PARSE_ERROR url=%s\n' "$target_url" >&2
        FAIL_COUNT=$((FAIL_COUNT + 1)); [ "$OVERALL_RC" -eq 0 ] && OVERALL_RC=2; continue
      fi
      if [ -z "$CC_VAL" ] && [ "$REQUIRE_CACHE_CONTROL" = "1" ]; then
        printf 'PROBE_MISSING_CACHE_CONTROL url=%s cache_control=""\n' "$target_url" >&2
        FAIL_COUNT=$((FAIL_COUNT + 1)); [ "$OVERALL_RC" -eq 0 ] && OVERALL_RC=2; continue
      fi
      if [ -n "$EXPECT_CACHE_CONTROL" ] && ! printf '%s' "$CC_VAL" | grep -qiF -- "$EXPECT_CACHE_CONTROL"; then
        printf 'PROBE_CACHE_MISMATCH url=%s cache_control="%s" expected_substring="%s"\n' \
          "$target_url" "$CC_VAL" "$EXPECT_CACHE_CONTROL" >&2
        FAIL_COUNT=$((FAIL_COUNT + 1)); [ "$OVERALL_RC" -eq 0 ] && OVERALL_RC=2; continue
      fi
      printf 'PROBE_OK url=%s cache_control="%s"\n' "$target_url" "$CC_VAL"
      OK_COUNT=$((OK_COUNT + 1))
      ;;
    124)
      printf 'PROBE_TIMEOUT url=%s limit=%ss\n' "$target_url" "$PROBE_TIMEOUT_SECONDS" >&2
      FAIL_COUNT=$((FAIL_COUNT + 1)); [ "$OVERALL_RC" -eq 0 ] || [ "$OVERALL_RC" -eq 2 ] && OVERALL_RC=1
      ;;
    1)
      printf 'PROBE_UNREACHABLE url=%s rc=1\n' "$target_url" >&2
      FAIL_COUNT=$((FAIL_COUNT + 1)); [ "$OVERALL_RC" -eq 0 ] || [ "$OVERALL_RC" -eq 2 ] && OVERALL_RC=1
      ;;
    3)
      printf 'PROBE_HTTP_ERROR url=%s rc=3\n' "$target_url" >&2
      FAIL_COUNT=$((FAIL_COUNT + 1)); if [ "$OVERALL_RC" -eq 0 ] || [ "$OVERALL_RC" -eq 1 ] || [ "$OVERALL_RC" -eq 2 ]; then OVERALL_RC=3; fi
      ;;
    4)
      printf 'PROBE_TLS_CERT_ERROR url=%s rc=4\n' "$target_url" >&2
      FAIL_COUNT=$((FAIL_COUNT + 1)); OVERALL_RC=4
      ;;
    *)
      printf 'PROBE_INTERNAL_ERROR url=%s rc=%s\n' "$target_url" "$RC" >&2
      FAIL_COUNT=$((FAIL_COUNT + 1)); [ "$OVERALL_RC" -eq 0 ] && OVERALL_RC=$EX_SOFTWARE
      ;;
  esac
done

printf 'PROBE_SUMMARY total=%d ok=%d failed=%d exit=%d\n' \
  "$TOTAL" "$OK_COUNT" "$FAIL_COUNT" "$OVERALL_RC" >&2

exit "$OVERALL_RC"
