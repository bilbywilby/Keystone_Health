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
