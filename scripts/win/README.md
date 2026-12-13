# Windows hosting scripts

Canonical file names (hyphenated; use these everywhere):

- `fdroid-repo-host.ps1` - firewall/WSL2 state, Caddy lifecycle, LAN URL.
- `sync-fdroid-repo.ps1` - build in WSL2, then start/verify serving.
- `Caddyfile` - Caddy config for `repo/` on `:8080`.

The sync wrapper defaults to `-ServeScriptPath .\scripts\win\fdroid-repo-host.ps1`.

Typical run (Administrator PowerShell on Windows 11):

```powershell
.\scripts\win\sync-fdroid-repo.ps1 -DistroName Ubuntu `
  -LinuxRepoDir /home/<user>/fdroid-repo -LanIp 192.168.1.50 -RestartCaddy
```

Then, from a second LAN device:

```bash
bash scripts/linux/fdroid_index_cache_check.sh 192.168.1.50 8080
```

These PowerShell scripts have not been executed in the Termux development sandbox;
run them once end-to-end on the Windows host before treating the bundle as canonical.

## Verification status

Proven in the Termux staging environment:

- `fdroid_key_backup.sh`: 0600 enforcement, fingerprint pin/match, archive and
  sha256 verification, and both negative guards (bad mode, mismatched pin).
- `fdroid_index_cache_check.sh`: exit 0 with all four indexes served using
  `no-store`, exit 1 when unreachable, exit 2 when reachable without a strict
  `Cache-Control`.
- All Linux scripts pass `bash -n`.

Not yet proven (requires the Windows 11 host with WSL2 and Caddy):

- The PowerShell host/sync scripts.
- Caddy header behavior and mirrored-networking LAN reachability.
- End-to-end: `sync-fdroid-repo.ps1 -RestartCaddy`, then both probes from a
  second LAN device.

Serving architecture: see `docs/adr/0005-serving-architecture.md`. Phase 1 keeps
this Windows/WSL2 path as the runtime gate; Phase 2 migrates serving to the
dedicated Ubuntu host via Tailscale Serve and demotes these scripts to dev tooling.
