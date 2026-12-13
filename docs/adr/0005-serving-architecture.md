# ADR-0005: Serving architecture - staged migration from WSL2/LAN to Tailscale Serve

- **Status:** Accepted
- **Date:** 2026-12-13
- **Supersedes:** none
- **Related:** ADR-0004, scripts/win/README.md, scripts/linux/fdroid_live_verify.sh

## Context

Two viable serving environments exist for the repository built by
`fdroid_repo_build.sh`:

1. **Windows 11 + WSL2 + Caddy** on cleartext `:8080` across the LAN, using
   mirrored networking (or `netsh portproxy` in NAT mode) and a Private-profile
   Windows firewall rule. `scripts/win/` was written and staged-verified for this.
2. **Dedicated LAN-wired Ubuntu host** running Caddy bound to `127.0.0.1`,
   exposed via `tailscale serve` at `https://<host>.<tailnet>.ts.net/`. This matches
   the standing guardrail that packet forwarding, subnet routing, exit nodes, and
   DNS enforcement stay on a dedicated host, not a container namespace.

## Decision

- **Phase 1 (now):** Verify the WSL2 path end-to-end as scoped: real-key build,
  `sync-fdroid-repo.ps1 -RestartCaddy`, `fdroid_live_verify.sh` from WSL2,
  cross-device probes, F-Droid first-add fingerprint match.
- **Phase 2 (after Phase 1 passes):** Migrate serving to the dedicated Ubuntu host
  behind Tailscale Serve. Caddy binds `127.0.0.1` only; `:8080` is not exposed to
  the LAN; the Archer router needs no forwarding rule or DHCP reservation for serving.
- `scripts/win/` is demoted to development-machine tooling after Phase 2 and is no
  longer runtime-gated.

## Consequences

- Transport trust moves from LAN position to the tailnet plus valid `ts.net` TLS;
  the F-Droid unencrypted-repository warning disappears.
- The F-Droid device requires the Tailscale client enrolled and healthy; repo
  availability tracks `tailscaled` status.
- Probe scripts accept both `http://` and `https://` as of `391bcca`. HTTPS against
  the cleartext Caddy listener fails naturally with `000`/exit 1, so no separate
  Phase-1 rejection flag is required.
- Unchanged: the fingerprint pin remains the integrity anchor in both phases. The
  pin binds the client to the signing key, not to a URL or transport. Verify the
  pinned `0600` record at first add in both phases.
- Phase 2 verification gate (to be defined when scheduled): Caddy on loopback,
  `tailscale serve` status, probes through the `ts.net` URL including
  `Cache-Control` pass-through confirmation, and fingerprint match.
