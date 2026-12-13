#!/usr/bin/env bash
# Live verification sequence for a served F-Droid repository.
# Usage: fdroid_live_verify.sh <lan-ip> [port] [--skip-manual]
set -euo pipefail
umask 077

HOST_IP="${1:?usage: $0 <lan-ip> [port] [--skip-manual]}"
PORT="${2:-8080}"
MODE="${3:-}"
BASE="http://${HOST_IP}:${PORT}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROBE="$SCRIPT_DIR/fdroid_index_cache_check.sh"
FULL="$SCRIPT_DIR/fdroid_http_verify.sh"

echo "=== 1. Listener reachability ==="
code="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 5 --max-time 10 "$BASE/" || true)"
echo "GET $BASE/ -> ${code:-000}"
[ "${code:-000}" != "000" ] || { echo "FAIL: listener unreachable" >&2; exit 1; }

echo "=== 2. Baseline happy path (expect 0) ==="
set +e; bash "$PROBE" "$HOST_IP" "$PORT"; rc=$?; set -e
echo "baseline exit=$rc"
[ "$rc" -eq 0 ] || { echo "FAIL: expected 0" >&2; exit 1; }

echo "=== 3. Header non-compliance (expect 2) ==="
if [ "$MODE" = "--skip-manual" ]; then
    echo "skipped (--skip-manual)"
else
    echo "Drop the index no-store rule from the Caddyfile, reload Caddy, press Enter..."
    read -r _
    set +e; bash "$PROBE" "$HOST_IP" "$PORT"; rc=$?; set -e
    echo "header-test exit=$rc (expect 2)"
    echo "Restore the Caddyfile and reload Caddy."
    read -r -p "Press Enter after restoring... " _
fi

echo "=== 4. Unreachability (expect 1) ==="
DEAD_PORT=$((PORT + 1))
set +e; bash "$PROBE" 127.0.0.1 "$DEAD_PORT"; rc=$?; set -e
echo "unreachable exit=$rc"
[ "$rc" -eq 1 ] || { echo "FAIL: expected 1" >&2; exit 1; }

echo "=== 5. Timing on full indexes ==="
time bash "$FULL" "$HOST_IP" "$PORT"
echo "live verification complete"
