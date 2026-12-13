#!/usr/bin/env bash
# Usage: fdroid_http_verify.sh <host|host:port|base-url> [port]
# URLs must point at the repository root; a path suffix is preserved. Cleartext HTTP only.
# Probe a served F-Droid repository before adding it to the Android client.
set -euo pipefail
umask 077

if [ "$#" -lt 1 ]; then
    echo "Usage: $0 <windows-lan-ip> [port] [expected-fingerprint]" >&2
    echo "Example: $0 192.168.1.50 8080" >&2
    exit 1
fi

TARGET="$1"
PORT="${2:-8080}"
EXPECTED_FP="${3:-}"
case "$TARGET" in
    https://*) echo "Error: https targets are not supported; use http on the LAN" >&2; exit 1 ;;
    http://*) BASE_URL="${TARGET%/}" ;;
    \[*\]) BASE_URL="http://${TARGET}:${PORT}" ;;
    *:*:*) BASE_URL="http://[${TARGET}]:${PORT}" ;;
    *:*) BASE_URL="http://${TARGET}" ;;
    *) BASE_URL="http://${TARGET}:${PORT}" ;;
esac

for bin in curl python3; do
    if ! command -v "$bin" >/dev/null 2>&1; then
        echo "Error: required tool '$bin' not found in PATH" >&2
        exit 1
    fi
done

tmp_dir="$(mktemp -d)"
chmod 0700 "$tmp_dir"
trap 'rm -rf "$tmp_dir"' EXIT

echo "=== 1. Probing endpoint: ${BASE_URL} ==="
probe_status="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 5 --max-time 10 "${BASE_URL}/" || echo "000")"
if [ "$probe_status" = "000" ]; then
    echo "Error: TCP connection failed or timed out to ${BASE_URL}/" >&2
    echo "Check: WSL2 mirrored/portproxy state, Windows Private firewall rule on TCP ${PORT}, Caddy listener, and LAN routing." >&2
    exit 1
fi
echo "[OK] Root HTTP status: ${probe_status}"

echo "=== 2. Checking index artifacts and response headers ==="
found_any_index=0
index_v2_file=""

for idx in index-v2.json index-v1.json index-v1.jar index.jar; do
    hdr_file="${tmp_dir}/${idx}.headers"
    body_file="${tmp_dir}/${idx}.body"
    code="$(curl -sS -D "$hdr_file" -o "$body_file" -w '%{http_code}' --connect-timeout 5 --max-time 15 "${BASE_URL}/${idx}" || echo "000")"

    if [ "$code" = "200" ]; then
        found_any_index=1
        bytes="$(wc -c < "$body_file")"
        echo "[OK] ${BASE_URL}/${idx} -> HTTP ${code} (${bytes} bytes)"

        grep -iE '^(cache-control|content-type|content-length|x-content-type-options|referrer-policy|etag|last-modified):' "$hdr_file" | tr -d '\r' | sed 's/^/     /' || true

        cache_hdr="$(grep -i '^cache-control:' "$hdr_file" | tr -d '\r' || true)"
        if printf '%s' "$cache_hdr" | grep -qiE 'no-store|no-cache|must-revalidate'; then
            echo "     [OK] Index cache directive prevents stale index reads"
        else
            echo "     [WARN] Index missing no-store/no-cache/must-revalidate directive" >&2
        fi

        if [ "$idx" = "index-v2.json" ]; then
            index_v2_file="$body_file"
        fi
    elif [ "$code" = "404" ]; then
        echo "[INFO] ${BASE_URL}/${idx} -> HTTP 404 (not present in this repo layout)"
    else
        echo "[WARN] ${BASE_URL}/${idx} -> HTTP ${code}" >&2
    fi
done

if [ "$found_any_index" -eq 0 ]; then
    echo "Error: none of index-v2.json, index-v1.json, index-v1.jar, or index.jar returned HTTP 200 at ${BASE_URL}" >&2
    echo "Verify Caddy root points directly at .../fdroid-repo/repo (not its parent directory)." >&2
    exit 1
fi

echo "=== 3. Validating JSON structure & sample package reachability ==="
if [ -n "$index_v2_file" ]; then
    python3 - "$index_v2_file" "$BASE_URL" "$tmp_dir" << 'PYEOF'
import json
import sys
import urllib.error
import urllib.request

index_path, base_url, tmp_dir = sys.argv[1], sys.argv[2], sys.argv[3]
with open(index_path, "r", encoding="utf-8") as fh:
    doc = json.load(fh)

repo_meta = doc.get("repo") or {}
repo_name = repo_meta.get("name") or "(unnamed)"
repo_ts = repo_meta.get("timestamp")
packages = doc.get("packages") or {}
print(f"[OK] Parsed index-v2.json: repo='{repo_name}', timestamp={repo_ts}, packages={len(packages)}")

sample_paths = []
for pkg_name, pkg_obj in packages.items():
    if not isinstance(pkg_obj, dict):
        continue
    versions = pkg_obj.get("versions") or {}
    if not isinstance(versions, dict):
        continue
    for ver_obj in versions.values():
        if isinstance(ver_obj, dict):
            file_meta = ver_obj.get("file") or {}
            rel_name = file_meta.get("name")
            if isinstance(rel_name, str) and rel_name:
                sample_paths.append((pkg_name, rel_name.lstrip("/")))
                break
    if len(sample_paths) >= 2:
        break

for pkg_name, rel_path in sample_paths:
    url = f"{base_url}/{rel_path}"
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            clen = resp.headers.get("Content-Length", "unknown")
            ccache = resp.headers.get("Cache-Control", "none")
            print(f"[OK] Sample asset HEAD {url} ({pkg_name}) -> HTTP {resp.status}, Content-Length={clen}, Cache-Control={ccache}")
    except urllib.error.HTTPError as exc:
        range_req = urllib.request.Request(url, headers={"Range": "bytes=0-15"})
        try:
            with urllib.request.urlopen(range_req, timeout=10) as rresp:
                print(f"[OK] Sample asset Range GET {url} ({pkg_name}) -> HTTP {rresp.status}")
        except Exception as rexc:
            print(f"[WARN] Sample asset check failed for {url}: HEAD={exc.code}, Range={rexc}", file=sys.stderr)
    except Exception as exc:
        print(f"[WARN] Sample asset HEAD failed for {url}: {exc}", file=sys.stderr)
PYEOF
fi

if [ -n "$EXPECTED_FP" ]; then
    echo "=== 4. Checking expected signing fingerprint ==="
    norm_expected="$(printf '%s' "$EXPECTED_FP" | tr -d '[:space:]:' | tr '[:lower:]' '[:upper:]')"
    matched_fp=0
    for f in "${tmp_dir}"/*.body; do
        [ -f "$f" ] || continue
        if grep -qi "$norm_expected" "$f" || grep -qi "$EXPECTED_FP" "$f"; then
            matched_fp=1
            break
        fi
    done
    if [ "$matched_fp" -eq 1 ]; then
        echo "[OK] Expected fingerprint substring matched in fetched index payload"
    else
        echo "[INFO] Fingerprint not found in raw index text (normal for index-v2.json/index-v1.json); compare against 'fdroid update' output and Android F-Droid prompt on first add."
    fi
fi

echo "=== Verification complete for ${BASE_URL} ==="
