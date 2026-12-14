run_target_twitch() {
  local tag="$1" artifact="$2" sha256="$3" dry_run="$4"
  local channel="${TWITCH_CHANNEL:-bilbywilby}"

  echo "[twitch] channel=${channel} tag=${tag} sha256=${sha256}"
  if [ "${dry_run}" -eq 1 ]; then
    echo "[twitch] DRY-RUN: would stage release stream/VOD announcement for ${channel} (${tag})"
    return 0
  fi

  if [ -n "${TWITCH_WEBHOOK_URL:-}" ] && command -v curl >/dev/null 2>&1; then
    curl -fsS -X POST "${TWITCH_WEBHOOK_URL}" \
      -H "Content-Type: application/json" \
      -d "{\"channel\":\"${channel}\",\"tag\":\"${tag}\",\"sha256\":\"${sha256}\"}"
  else
    echo "[twitch] Staged announcement metadata for '${channel}', tag '${tag}', artifact '$(basename "${artifact}")'."
  fi
}
