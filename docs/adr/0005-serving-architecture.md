# ADR-0005: Serving architecture - dedicated Ubuntu host with Tailscale Serve

- **Status:** Accepted
- **Date:** 2026-12-13
- **Supersedes:** the hosting portions of the WSL2/Windows serving plan (not ADR-0004's
  Kotlin-vs-bash decision, which stands).

## Context

The infrastructure notes say packet forwarding, subnet routing, exit nodes, and
local DNS belong on a dedicated LAN-wired Linux/Ubuntu host, not in a container
namespace. The earlier plan served the F-Droid repo from Windows 11 + WSL2 with
mirrored networking and a Windows firewall rule.

## Decision

1. Serve the F-Droid repository from the **dedicated Ubuntu host**.
2. Bind Caddy to **127.0.0.1:8080** and expose it through **Tailscale Serve**
   (`https://<host>.<tailnet>.ts.net`), which provides a valid TLS certificate.
3. Treat the Windows/WSL2 orchestration (`scripts/win/*`, mirrored networking,
   portproxy, Windows firewall) as **development tooling only**, not a runtime gate.
4. Keep the signing-fingerprint pin as the integrity anchor: Tailscale changes
   transport trust, not index-signing trust.

## Consequences

- The probe scripts accept both `http://` (LAN/cleartext Caddy) and `https://`
  (Tailscale Serve with a valid certificate).
- The F-Droid device must run the Tailscale client to resolve the `ts.net` name.
- `tailscale serve` syntax is version-dependent; verify on the host.
- Caddy header pass-through across the serve proxy needs one live probe.
- Windows firewall/portproxy verification is retired for the runtime path.
