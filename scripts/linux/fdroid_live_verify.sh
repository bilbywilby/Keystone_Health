#!/usr/bin/env bash
# Live verification for a served F-Droid repository.
#
# Run this INSIDE WSL2 (it needs Caddy control for step 3). Then run the plain
# probes from a second LAN device to prove the firewall/mirrored-network path.
#
# Usage: fdroid_live_verify.sh <lan-ip> [port] [--skip-manual]
# Env:   CADDYFILE_PATH (default /etc/caddy/Caddyfile)
#        CADDY_RELOAD_CMD (default "sudo systemctl reload caddy")
set -euo pipefail
umask 077

HOST_IP="${1:?usage: $0 <lan-ip> [port] [--skip-manual]}"
PORT="${2:-8080}"
MODE="${3:-}"
BASE="http://${HOST_IP}:${PORT}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROBE="$SCRIPT_DIR/fdroid_index_cache_check.sh"
FULL="$SCRIPT_DIR/fdroid_http_verify.sh"
CADDYFILE_PATH="${CADDYFILE_PATH:-/etc/caddy/Caddyfile}"
CADDY_RELOAD_CMD="${CADDY_RELOAD_CMD:-sudo systemctl reload caddy}"

echo "=== 1. Listener reachability ==="
code="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 5 --max-time 10 "$BASE/" || true)"
echo "GET $BASE/ -> ${code:-000}"
[ "${code:-000}" != "000" ] || { echo "FAIL: listener unreachable" >&2; exit 1; }

echo "=== 2. Baseline happy path (expect 0) ==="
set +e; bash "$PROBE" "$HOST_IP" "$PORT"; rc=$?; set -e
echo "baseline exit=$rc"
[ "$rc" -eq 0 ] || { echo "FAIL: expected 0" >&2; exit 1; }

echo "=== 3. Header non-compliance (expect 2, then restore) ==="
if [ "$MODE" = "--skip-manual" ]; then
    echo "skipped (--skip-manual)"
else
    [ -f "$CADDYFILE_PATH" ] || { echo "FAIL: missing $CADDYFILE_PATH" >&2; exit 1; }
    if command -v caddy >/dev/null 2>&1; then
        caddy validate --config "$CADDYFILE_PATH" >/dev/null 2>&1 \
            || { echo "FAIL: caddy validate failed for $CADDYFILE_PATH" >&2; exit 1; }
    fi
    if command -v pgrep >/dev/null 2>&1 && ! pgrep -af caddy | grep -Fq "$CADDYFILE_PATH"; then
        echo "WARN: no running caddy process references $CADDYFILE_PATH" >&2
    fi
    backup="$(mktemp "${TMPDIR:-/tmp}/caddyfile.XXXXXX")"
    cp "$CADDYFILE_PATH" "$backup"
    CADDY_MUTATED=0
    restore_caddy() {
        if [ "${CADDY_MUTATED:-0}" -eq 1 ]; then
            cp "$backup" "$CADDYFILE_PATH"
            eval "$CADDY_RELOAD_CMD" || true
            CADDY_MUTATED=0
        fi
        rm -f "$backup"
    }
    trap restore_caddy EXIT
    trap 'restore_caddy; exit 130' INT
    trap 'restore_caddy; exit 143' TERM

    echo "Edit $CADDYFILE_PATH to drop the index no-store rule and reload Caddy."
    # Conservative: the edit may happen at any point during the prompt, so mark
    # mutated before waiting and restore the backup on any abort.
    CADDY_MUTATED=1
    read -r -p "Press Enter once the weakened rule is live... " _
    set +e; bash "$PROBE" "$HOST_IP" "$PORT"; rc=$?; set -e
    echo "header-test exit=$rc (expect 2)"

    echo "Restoring the original Caddyfile..."
    restore_caddy
    trap - EXIT INT TERM

    restored=""
    for _ in 1 2 3; do
        restored="$(curl -sSI --connect-timeout 5 --max-time 10 "$BASE/index-v2.json" | tr -d '\r' | grep -i '^cache-control:' || true)"
        printf '%s' "$restored" | grep -qiE 'no-store|no-cache|must-revalidate' && break
        sleep 1
    done
    echo "restored ${restored:-Cache-Control: <none>}"
    printf '%s' "$restored" | grep -qiE 'no-store|no-cache|must-revalidate' \
        || { echo "FAIL: strict Cache-Control not restored" >&2; exit 1; }
fi

echo "=== 4. Unreachability (expect 1) ==="
DEAD_PORT="$(python3 - <<'PY'
import socket
s = socket.socket()
s.bind(("127.0.0.1", 0))
print(s.getsockname()[1])
s.close()
PY
)"
set +e; out="$(bash "$PROBE" 127.0.0.1 "$DEAD_PORT" 2>&1)"; rc=$?; set -e
printf '%s\n' "$out" | tail -2
echo "unreachable exit=$rc (port $DEAD_PORT)"
[ "$rc" -eq 1 ] || { echo "FAIL: expected 1" >&2; exit 1; }
printf '%s' "$out" | grep -q 'unreachable' || { echo "FAIL: missing unreachable diagnostic" >&2; exit 1; }

echo "=== 5. Timing on full indexes ==="
time bash "$FULL" "$HOST_IP" "$PORT"
echo "live verification complete"
