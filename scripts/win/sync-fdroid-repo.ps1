#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$DistroName = "Ubuntu",
    [string]$LinuxRepoDir = "/home/<user>/fdroid-repo",
    [string]$BuildScriptRelPath = "scripts/linux/fdroid_repo_build.sh",
    [string]$ServeScriptPath = ".\scripts\win\fdroid-repo-host.ps1",
    [string]$LanIp = "",
    [switch]$RestartCaddy
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $ServeScriptPath)) {
    throw "Serve script not found at: $ServeScriptPath"
}

$linuxBuildScript = "$LinuxRepoDir/$BuildScriptRelPath"
Write-Host "=== Step 1: Running repository build in WSL2 ($DistroName) ==="
$buildCmd = "FDROID_REPO_DIR='$LinuxRepoDir' bash '$linuxBuildScript'"
& wsl.exe -d $DistroName -- bash -lc $buildCmd
if ($LASTEXITCODE -ne 0) {
    throw "fdroid_repo_build.sh failed in $DistroName with exit code $LASTEXITCODE. Aborting serve sync."
}

if ($RestartCaddy) {
    Write-Host "=== Step 2: Stopping existing Caddy instance before reload ==="
    & $ServeScriptPath -Action stop -DistroName $DistroName -LinuxRepoDir $LinuxRepoDir
}

Write-Host "=== Step 3: Starting/verifying LAN serve state ==="
& $ServeScriptPath -Action start -DistroName $DistroName -LinuxRepoDir $LinuxRepoDir
if ($LASTEXITCODE -ne 0) {
    throw "fdroid-repo-host.ps1 failed with exit code $LASTEXITCODE."
}

Write-Host "=== Step 4: Final status and client URL ==="
& $ServeScriptPath -Action status -DistroName $DistroName -LinuxRepoDir $LinuxRepoDir

Write-Host "=== Step 5: Verifying index endpoints (HTTP 200 + Cache-Control) ==="
if ([string]::IsNullOrWhiteSpace($LanIp)) {
    throw "Provide -LanIp (Windows LAN IPv4) for the index cache check."
}
$checkScript = "$LinuxRepoDir/scripts/linux/fdroid_index_cache_check.sh"
& wsl.exe -d $DistroName -- bash -lc "bash '$checkScript' '$LanIp' 8080"
$checkExit = $LASTEXITCODE
if ($checkExit -eq 2) {
    throw "Index endpoints reachable but Cache-Control strictness failed. Fix Caddyfile headers and reload Caddy, then re-run."
}
if ($checkExit -eq 1) {
    throw "No index endpoint reachable at http://${LanIp}:8080. Check Caddy process, firewall rule, and WSL2 networking mode."
}
Write-Host "All index endpoints verified (HTTP 200 with strict Cache-Control)."
