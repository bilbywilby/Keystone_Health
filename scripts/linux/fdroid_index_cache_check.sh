#!/usr/bin/env bash
# Usage: fdroid_index_cache_check.sh <host|host:port|base-url> [port]
# URLs must point at the repository root; a path suffix is preserved. Cleartext HTTP only.
# Verify F-Droid index endpoints return HTTP 200 with strict cache headers.
set -euo pipefail
umask 077

if [ "$#" -lt 1 ]; then
    echo "Usage: $0 <windows-lan-ip> [port]" >&2
    echo "Example: $0 192.168.1.50 8080" >&2
    exit 1
fi

TARGET="$1"
PORT="${2:-8080}"
case "$TARGET" in
    https://*) echo "Error: https targets are not supported; use http on the LAN" >&2; exit 1 ;;
    http://*) BASE_URL="${TARGET%/}" ;;
    \[*\]) BASE_URL="http://${TARGET}:${PORT}" ;;
    *:*:*) BASE_URL="http://[${TARGET}]:${PORT}" ;;
    *:*) BASE_URL="http://${TARGET}" ;;
    *) BASE_URL="http://${TARGET}:${PORT}" ;;
esac

if ! command -v curl >/dev/null 2>&1; then
    echo "Error: 'curl' is required in PATH" >&2
    exit 1
fi

tmp_hdr="$(mktemp)"
trap 'rm -f "$tmp_hdr"' EXIT

checked=0
failures=0
unreachable=0

for path in index-v2.json index-v1.json index-v1.jar index.jar; do
    : > "$tmp_hdr"
    code="$(curl -sS -D "$tmp_hdr" -o /dev/null -w '%{http_code}' --connect-timeout 5 --max-time 10 "${BASE_URL}/${path}")" || true
    code="${code:-000}"

    if [ "$code" = "404" ]; then
        echo "[SKIP] ${BASE_URL}/${path} -> HTTP 404"
        continue
    fi

    if [ "$code" = "000" ]; then
        echo "[FAIL] ${BASE_URL}/${path} -> HTTP 000 (unreachable)" >&2
        failures=$((failures + 1))
        unreachable=$((unreachable + 1))
        continue
    fi

    checked=$((checked + 1))
    cache_val="$(grep -i '^cache-control:' "$tmp_hdr" | sed -E 's/^[^:]+:[[:space:]]*//' | tr -d '\r' | head -n 1 || true)"

    if [ "$code" != "200" ]; then
        echo "[FAIL] ${BASE_URL}/${path} -> HTTP ${code} (Cache-Control: ${cache_val:-<none>})" >&2
        failures=$((failures + 1))
        continue
    fi

    if printf '%s' "$cache_val" | grep -qiE 'no-store|no-cache|must-revalidate'; then
        echo "[OK]   ${BASE_URL}/${path} -> HTTP 200 | Cache-Control: ${cache_val}"
    else
        echo "[FAIL] ${BASE_URL}/${path} -> HTTP 200 | Cache-Control missing or non-strict: ${cache_val:-<none>}" >&2
        failures=$((failures + 1))
    fi
done

if [ "$checked" -eq 0 ] || [ "$unreachable" -gt 0 ]; then
    echo "[FAIL] Index endpoint unreachable at ${BASE_URL} (unreachable=${unreachable})" >&2
    exit 1
fi

if [ "$failures" -gt 0 ]; then
    exit 2
fi
