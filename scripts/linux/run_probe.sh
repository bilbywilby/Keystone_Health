#!/usr/bin/env bash
# Invoke tls_probe.py and map its exit code to an explicit probe outcome.
set -euo pipefail

if [ "$#" -ne 1 ]; then
  printf 'usage: %s <url>\n' "$0" >&2
  exit 2
fi

TARGET_URL="$1"
PROBE_SCRIPT="${PROBE_SCRIPT:-$(dirname "$0")/tls_probe.py}"

if [ ! -r "$PROBE_SCRIPT" ]; then
  printf 'probe script not readable: %s\n' "$PROBE_SCRIPT" >&2
  exit 1
fi

set +e
JSON_LINE="$(python3 "$PROBE_SCRIPT" "$TARGET_URL")"
RC="$?"
set -e

[ -n "$JSON_LINE" ] && printf '%s\n' "$JSON_LINE" >&2

case "$RC" in
  0)
    printf 'PROBE_OK url=%s\n' "$TARGET_URL"
    exit 0
    ;;
  1)
    printf 'PROBE_UNREACHABLE url=%s rc=1\n' "$TARGET_URL" >&2
    exit 1
    ;;
  2)
    printf 'PROBE_HTTP_ERROR url=%s rc=2\n' "$TARGET_URL" >&2
    exit 2
    ;;
  3)
    printf 'PROBE_TLS_CERT_ERROR url=%s rc=3\n' "$TARGET_URL" >&2
    exit 3
    ;;
  *)
    printf 'PROBE_INTERNAL_ERROR url=%s rc=%s\n' "$TARGET_URL" "$RC" >&2
    exit 1
    ;;
esac
