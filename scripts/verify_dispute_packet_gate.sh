#!/usr/bin/env bash
set -euo pipefail
umask 077

REPO_DIR="${KH_REPO_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
CLAIM_ID="${CLAIM_ID:-VERIFY-001}"
FIXTURE_REL="${INPUT:-examples/appeal_packet_input.json}"

test -f "$REPO_DIR/Makefile"
test -f "$REPO_DIR/MANIFEST.sha256"
test -f "$REPO_DIR/scripts/compile_dispute_packet.py"

STAGE_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/kh_gate.XXXXXX")"
trap 'rm -rf "$STAGE_ROOT"' EXIT
chmod 0700 "$STAGE_ROOT"

LIVE_HASH_BEFORE="$(sha256sum "$REPO_DIR/MANIFEST.sha256" | awk '{print $1}')"

LC_ALL=C make -C "$REPO_DIR" verify-dispute-packet INPUT="$FIXTURE_REL" CLAIM_ID="$CLAIM_ID" >/dev/null

LIVE_HASH_AFTER="$(sha256sum "$REPO_DIR/MANIFEST.sha256" | awk '{print $1}')"
test "$LIVE_HASH_BEFORE" = "$LIVE_HASH_AFTER"
echo "PASS: dispute-packet gate verified; MANIFEST.sha256 unchanged ($LIVE_HASH_AFTER)"
