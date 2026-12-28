#!/usr/bin/env sh
set -eu
umask 077

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="${TMPDIR:-/tmp}/keystone-demo.$$"
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT INT TERM

echo "== sanitize_eob (invisible char demo) =="
python3 "$ROOT/scripts/sanitize_eob.py" "$ROOT/examples/eob_with_invisible_chars.txt" | tail -5

echo
echo "== rules_time_machine (replay) =="
python3 "$ROOT/scripts/rules_time_machine.py" replay CLM-2026-001234 2026-03-15 | tail -5

echo
echo "== compile_appeal_packet (synthetic) =="
(
  cd "$TMP"
  python3 "$ROOT/scripts/compile_appeal_packet.py" "$ROOT/examples/appeal_packet_input.json" 2026-11-01 2026-11-06 en | tail -5
  test -s appeal_dispute_bundle.txt && echo "bundle_bytes=$(wc -c < appeal_dispute_bundle.txt)"
)

echo
echo "== practice scenarios (synthetic) =="
python3 "$ROOT/scripts/check_scenarios.py" "$ROOT/examples/scenarios" | tail -5

echo
echo "DEMO OK (synthetic data only)"
