#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet("ensure-config", "ensure-firewall", "start", "stop", "status", "all")]
    [string]$Action = "all",
    [string]$DistroName = "Ubuntu",
    [string]$CaddyfilePath = "/home/<user>/fdroid-repo/Caddyfile",
    [int]$Port = 8080,
    [string]$FirewallRuleName = "FDroid Repo 8080"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Assert-MirroredConfig {
    $wslConfigPath = Join-Path -Path $env:USERPROFILE -ChildPath ".wslconfig"
    if (-not (Test-Path -LiteralPath $wslConfigPath -PathType Leaf)) {
        throw "Missing $wslConfigPath. Add 'networkingMode=mirrored' under [wsl2] and run 'wsl --shutdown'."
    }

    $content = Get-Content -LiteralPath $wslConfigPath -Raw
    if ($content -notmatch '(?im)^\s*networkingMode\s*=\s*mirrored\s*(#.*)?$') {
        throw "$wslConfigPath does not set 'networkingMode=mirrored' under [wsl2]. Update it and run 'wsl --shutdown'."
    }

    Write-Output "[ok] Mirrored networking confirmed in $wslConfigPath"
}

function Ensure-FirewallRule {
    $existing = Get-NetFirewallRule -DisplayName $FirewallRuleName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        New-NetFirewallRule `
            -DisplayName $FirewallRuleName `
            -Direction Inbound `
            -LocalPort $Port `
            -Protocol TCP `
            -Action Allow `
            -Profile Private | Out-Null
        Write-Output "[ok] Created firewall rule '$FirewallRuleName' for TCP $Port (Private profile)."
    }
    else {
        Write-Output "[ok] Firewall rule '$FirewallRuleName' already exists."
    }
}

function Invoke-WslBash {
    param([Parameter(Mandatory = $true)][string]$Command)

    $output = & wsl.exe -d $DistroName -- bash -lc $Command 2>&1
    if ($LASTEXITCODE -ne 0) {
        $joined = ($output | Out-String).Trim()
        throw "WSL command failed in '$DistroName' (exit $LASTEXITCODE): $joined"
    }
    return $output
}

function Get-CaddyStatus {
    $pids = Invoke-WslBash -Command "pgrep -x caddy || true"
    $running = -not [string]::IsNullOrWhiteSpace(($pids | Out-String).Trim())
    [PSCustomObject]@{
        Distro  = $DistroName
        Port    = $Port
        Running = $running
        Pids    = (($pids | Where-Object { $_ }) -join ",")
    }
}

function Start-CaddyService {
    $st = Get-CaddyStatus
    if ($st.Running) {
        Write-Output "[ok] Caddy is already running in '$DistroName' (PIDs: $($st.Pids))."
        return
    }

    # Escape for a bash single-quoted string: close, escaped quote, reopen.
    $escapedCfg = "'" + $CaddyfilePath.Replace("'", "'\''") + "'"
    $cmd = "command -v caddy >/dev/null 2>&1 && caddy validate --config $escapedCfg && nohup caddy run --config $escapedCfg >/tmp/caddy-fdroid.log 2>&1 < /dev/null & sleep 0.4 && pgrep -x caddy >/dev/null"
    Invoke-WslBash -Command $cmd | Out-Null

    $after = Get-CaddyStatus
    if (-not $after.Running) {
        throw "Caddy failed to stay running in '$DistroName'. Check /tmp/caddy-fdroid.log inside WSL."
    }
    Write-Output "[ok] Started Caddy in '$DistroName' on :$Port (PIDs: $($after.Pids))."
}

function Stop-CaddyService {
    $st = Get-CaddyStatus
    if (-not $st.Running) {
        Write-Output "[ok] Caddy is not running in '$DistroName'."
        return
    }

    Invoke-WslBash -Command "pkill -x caddy || true" | Out-Null
    Write-Output "[ok] Stopped Caddy in '$DistroName'."
}

switch ($Action) {
    "ensure-config" {
        Assert-MirroredConfig
    }
    "ensure-firewall" {
        Ensure-FirewallRule
    }
    "start" {
        Assert-MirroredConfig
        Start-CaddyService
    }
    "stop" {
        Stop-CaddyService
    }
    "status" {
        Get-CaddyStatus | Format-Table -AutoSize
    }
    "all" {
        Assert-MirroredConfig
        Ensure-FirewallRule
        Start-CaddyService
    }
}
