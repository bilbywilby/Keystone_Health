# ADR-0005: F-Droid build/serve split and staged serving architecture

- **Status:** Accepted
- **Date:** 2026-12-13
- **Related:** ADR-0004, scripts/win/README.md, scripts/linux/fdroid_live_verify.sh

## Context

The F-Droid pipeline fills two roles: build/sign (fdroidserver, key material,
index generation) and serve (HTTP exposure of `repo/`). Available environments
are a Windows 11 machine with WSL2 Ubuntu, and a dedicated LAN-wired Ubuntu host
that also runs Tailscale (subnet routing, split DNS). The infrastructure
guardrail puts these roles on a dedicated host, not a container namespace.

## Decision

1. **Role split:** Ubuntu builds and signs; an HTTP front-end serves `repo/`.
   Caddy is the front-end in both stages, and the build scripts
   (`fdroid_repo_build.sh`, `fdroid_key_backup.sh`) are stage-invariant.
2. **Stage 1 - WSL2 LAN serving (first host session):** Caddy inside WSL2 serves
   cleartext `:8080` through mirrored networking (or `netsh portproxy` fallback)
   and a Private-profile firewall rule, orchestrated by
   `fdroid-repo-host.ps1` / `sync-fdroid-repo.ps1`. This validates the script
   stack as written. Status: runtime-pending.
3. **Stage 2 - Dedicated Ubuntu host (second host session):** Caddy binds
   `127.0.0.1:8080` only; `tailscale serve` exposes it at
   `https://<host>.<tailnet>.ts.net` with a valid certificate. No router
   forwarding or DHCP reservation is needed, and 8080 never leaves loopback.
   The Windows/WSL2 layer becomes development-machine tooling.
4. **Trust model (both stages):** integrity rests on the SHA-256
   signing-fingerprint pin (`0600` runtime record), verified at F-Droid first
   add before enabling installs, not on transport. TLS reduces observation and
   spoofing surface but never substitutes for the pin.
5. **Probe evolution:** the probes accept both `http://` and `https://` as of
   `391bcca`. HTTPS against the stage-1 cleartext listener fails naturally
   (`000`/exit 1), so no stage-1 rejection flag is kept. Before stage 2,
   confirm TLS verification succeeds against the `ts.net` certificate with no
   `-k`.

## Consequences

- Two live verification sessions. Session 1 retires the WSL2 runtime-pending
  items (firewall, mirrored networking, Caddy reload, interrupt-safe step 3).
  Session 2 proves `tailscale serve` pass-through (headers intact), stage-2
  probe behavior, and cross-device access via tailnet addressing.
- `scripts/win/` stays fully relevant through session 1, then becomes dev
  tooling (retained, not deleted).
- The F-Droid cleartext warning appears only in stage 1 and is documented as
  expected there.
- Both stages share one acceptance criterion: all probes exit 0 from a second
  device, and the first-add fingerprint matches the pin.
