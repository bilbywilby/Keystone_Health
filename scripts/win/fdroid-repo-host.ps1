#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet("start", "stop", "status", "firewall")]
    [string]$Action = "status",

    [string]$DistroName = "Ubuntu",

    [string]$LinuxRepoDir = "/home/<user>/fdroid-repo",

    [int]$Port = 8080,

    [string]$FirewallRuleName = "FDroid Repo 8080"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Test-IsAdministrator {
    $currentIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($currentIdentity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Ensure-PrivateFirewallRule {
    param([string]$RuleName, [int]$TcpPort)

    $existing = Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        if (-not (Test-IsAdministrator)) {
            throw "Firewall rule '$RuleName' does not exist. Re-run PowerShell as Administrator to create it."
        }
        New-NetFirewallRule -DisplayName $RuleName -Direction Inbound -LocalPort $TcpPort `
            -Protocol TCP -Action Allow -Profile Private | Out-Null
        Write-Host "[OK] Created firewall rule '$RuleName' for TCP $TcpPort on Private profile."
    }
    else {
        $enabledRules = @($existing | Where-Object { $_.Enabled -eq 'True' -and $_.Action -eq 'Allow' })
        if ($enabledRules.Count -eq 0) {
            if (-not (Test-IsAdministrator)) {
                throw "Firewall rule '$RuleName' is disabled or blocked. Re-run PowerShell as Administrator to enable it."
            }
            Set-NetFirewallRule -DisplayName $RuleName -Enabled True -Action Allow -Profile Private | Out-Null
            Write-Host "[OK] Enabled firewall rule '$RuleName' for TCP $TcpPort on Private profile."
        }
        else {
            Write-Host "[OK] Firewall rule '$RuleName' already active for TCP $TcpPort."
        }
    }
}

function Test-WslMirroredMode {
    $wslConfigPath = Join-Path -Path $env:USERPROFILE -ChildPath ".wslconfig"
    if (-not (Test-Path -LiteralPath $wslConfigPath)) {
        Write-Warning "No .wslconfig found at $wslConfigPath. Add 'networkingMode=mirrored' under [wsl2] and run 'wsl --shutdown'."
        return
    }

    $content = Get-Content -LiteralPath $wslConfigPath -Raw
    if ($content -match '(?im)^\s*networkingMode\s*=\s*mirrored\s*(#.*)?$') {
        Write-Host "[OK] .wslconfig specifies networkingMode=mirrored."
    }
    else {
        Write-Warning ".wslconfig at $wslConfigPath does not explicitly set 'networkingMode=mirrored'."
    }
}

function Get-PrimaryLanIPv4 {
    $candidates = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object {
            $_.IPAddress -notlike "127.*" -and
            $_.IPAddress -notlike "169.254.*" -and
            $_.InterfaceAlias -notmatch "WSL|vEthernet|Tailscale|ZeroTier|Loopback"
        } |
        Sort-Object -Property InterfaceMetric

    if ($candidates) {
        return ($candidates | Select-Object -First 1).IPAddress
    }

    $fallback = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
        Select-Object -First 1

    if ($fallback) {
        return $fallback.IPAddress
    }

    return "<windows-lan-ip>"
}

function Invoke-WslBash {
    param([string]$Command)
    $output = & wsl.exe -d $DistroName -- bash -lc $Command 2>&1
    return @{
        ExitCode = $LASTEXITCODE
        Output   = (($output | Out-String).Trim())
    }
}

$caddyfilePath = "$LinuxRepoDir/Caddyfile"
$repoSubdir = "$LinuxRepoDir/repo"
$lanIp = Get-PrimaryLanIPv4

switch ($Action) {
    "firewall" {
        Test-WslMirroredMode
        Ensure-PrivateFirewallRule -RuleName $FirewallRuleName -TcpPort $Port
    }

    "start" {
        Test-WslMirroredMode
        Ensure-PrivateFirewallRule -RuleName $FirewallRuleName -TcpPort $Port

        $checkCmd = @"
test -f '$caddyfilePath' || { echo 'MISSING_CADDYFILE'; exit 2; }
test -d '$repoSubdir' || { echo 'MISSING_REPO_DIR'; exit 3; }
if pgrep -f "caddy run --config $caddyfilePath" >/dev/null 2>&1; then
    echo 'ALREADY_RUNNING'
    exit 0
fi
nohup caddy run --config '$caddyfilePath' --adapter caddyfile >/dev/null 2>&1 &
sleep 1
if pgrep -f "caddy run --config $caddyfilePath" >/dev/null 2>&1; then
    echo 'STARTED'
    exit 0
else
    echo 'START_FAILED'
    exit 4
fi
"@
        $res = Invoke-WslBash -Command $checkCmd
        switch ($res.Output) {
            "MISSING_CADDYFILE" { throw "Caddyfile not found in $DistroName at $caddyfilePath" }
            "MISSING_REPO_DIR"  { throw "F-Droid repo directory not found in $DistroName at $repoSubdir" }
            "START_FAILED"      { throw "Caddy failed to start in $DistroName. Check $LinuxRepoDir/caddy-8080.log" }
            default {
                Write-Host "[OK] Caddy ($($res.Output)) in $DistroName serving $repoSubdir on :$Port"
                Write-Host "     Android F-Droid URL: http://${lanIp}:$Port"
            }
        }
    }

    "stop" {
        $stopCmd = @"
if pgrep -f "caddy run --config $caddyfilePath" >/dev/null 2>&1; then
    pkill -f "caddy run --config $caddyfilePath"
    echo 'STOPPED'
else
    echo 'NOT_RUNNING'
fi
"@
        $res = Invoke-WslBash -Command $stopCmd
        Write-Host "[OK] Caddy status in $DistroName`: $($res.Output)"
    }

    "status" {
        Test-WslMirroredMode
        $rule = Get-NetFirewallRule -DisplayName $FirewallRuleName -ErrorAction SilentlyContinue
        $ruleState = if ($rule) { "$($rule.Enabled)/$($rule.Action)" } else { "MISSING" }

        $statusCmd = @"
if pgrep -f "caddy run --config $caddyfilePath" >/dev/null 2>&1; then
    echo 'RUNNING'
else
    echo 'STOPPED'
fi
ls -1 '$repoSubdir' 2>/dev/null | grep -E '^(index-v2\.json|index-v1\.json|index\.jar)$' | tr '\n' ',' || true
"@
        $res = Invoke-WslBash -Command $statusCmd
        $lines = $res.Output -split "`n"
        $procState = if ($lines.Length -ge 1 -and $lines[0]) { $lines[0] } else { "UNKNOWN" }
        $indices = if ($lines.Length -ge 2) { $lines[1].TrimEnd(',') } else { "" }

        Write-Host "Distro:         $DistroName"
        Write-Host "Caddy Process:  $procState"
        Write-Host "Repo Directory: $repoSubdir"
        Write-Host "Found Indices:  $(if ($indices) { $indices } else { 'none detected yet' })"
        Write-Host "Firewall Rule:  $FirewallRuleName ($ruleState)"
        Write-Host "F-Droid URL:    http://${lanIp}:$Port"
    }
}
