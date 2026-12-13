#Requires -RunAsAdministrator
<#
.SYNOPSIS
  Serve the F-Droid repo built in WSL2 Ubuntu to the LAN from Windows 11.

.DESCRIPTION
  WSL2 (NAT mode) gets a new IP after every restart, so the portproxy rule must be
  refreshed. With mirrored networking (Windows 11 22H2+), no portproxy is needed.
  This script only manages the Windows side; the static server runs in Ubuntu.

.EXAMPLE
  .\fdroid_repo_serve.ps1 -Action start
  .\fdroid_repo_serve.ps1 -Action refresh
  .\fdroid_repo_serve.ps1 -Action status
  .\fdroid_repo_serve.ps1 -Action stop
#>
[CmdletBinding()]
param(
    [ValidateSet('start', 'stop', 'status', 'refresh')]
    [string]$Action = 'status',

    [int]$Port = 8080,

    [string]$FirewallRule = 'FDroid Repo',

    [string]$WslRepoDir = '~/fdroid-repo/repo'
)

$ErrorActionPreference = 'Stop'

function Get-WslIp {
    $raw = (wsl -e hostname -I) 2>$null
    if (-not $raw) {
        throw 'Could not read the WSL2 IP address. Is WSL running?'
    }
    return ($raw.Trim() -split '\s+')[0]
}

function Test-MirroredNetworking {
    $config = Join-Path $env:USERPROFILE '.wslconfig'
    if (-not (Test-Path $config)) { return $false }
    return [bool](Select-String -Path $config -Pattern '^\s*networkingMode\s*=\s*mirrored' -Quiet)
}

function Remove-PortProxy {
    netsh interface portproxy delete v4tov4 listenport=$Port listenaddress=0.0.0.0 2>$null | Out-Null
}

function Add-PortProxy([string]$WslIp) {
    Remove-PortProxy
    netsh interface portproxy add v4tov4 listenport=$Port listenaddress=0.0.0.0 connectport=$Port connectaddress=$WslIp | Out-Null
    Write-Host "portproxy: 0.0.0.0:$Port -> ${WslIp}:$Port"
}

function Ensure-FirewallRule {
    $existing = Get-NetFirewallRule -DisplayName $FirewallRule -ErrorAction SilentlyContinue
    if (-not $existing) {
        New-NetFirewallRule -DisplayName $FirewallRule -Direction Inbound `
            -LocalPort $Port -Protocol TCP -Action Allow -Profile Private | Out-Null
        Write-Host "Firewall rule '$FirewallRule' created for TCP $Port (Private)."
    } else {
        Write-Host "Firewall rule '$FirewallRule' already present."
    }
}

function Get-LanAddress {
    $ip = Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object {
            $_.InterfaceAlias -notmatch 'Loopback|WSL|vEthernet' -and
            $_.IPAddress -notlike '169.254.*'
        } |
        Select-Object -First 1
    if ($ip) { return $ip.IPAddress }
    return '<windows-lan-ip>'
}

switch ($Action) {
    'start' {
        if (Test-MirroredNetworking) {
            Write-Host 'Mirrored networking detected: no portproxy required.'
        } else {
            Add-PortProxy (Get-WslIp)
        }
        Ensure-FirewallRule
        wsl -e bash -lc "cd $WslRepoDir && (pgrep -f 'http.server $Port' >/dev/null || nohup python3 -m http.server $Port --bind 0.0.0.0 >/tmp/fdroid-http.log 2>&1 &)"
        Write-Host "Repository URL: http://$(Get-LanAddress):$Port"
    }
    'refresh' {
        if (Test-MirroredNetworking) {
            Write-Host 'Mirrored networking detected: nothing to refresh.'
        } else {
            Add-PortProxy (Get-WslIp)
        }
    }
    'stop' {
        Remove-PortProxy
        wsl -e bash -lc "pkill -f 'http.server $Port' 2>/dev/null || true"
        Write-Host 'Stopped the WSL2 static server and removed the portproxy rule.'
    }
    'status' {
        Write-Host '--- portproxy ---'
        netsh interface portproxy show all
        Write-Host '--- firewall ---'
        Get-NetFirewallRule -DisplayName $FirewallRule -ErrorAction SilentlyContinue |
            Select-Object DisplayName, Enabled, Profile, Direction | Format-Table
        Write-Host '--- wsl server ---'
        wsl -e bash -lc "pgrep -af 'http.server $Port' || echo 'server not running'"
        Write-Host "Repository URL: http://$(Get-LanAddress):$Port"
    }
}
