Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $scriptDir 'poller.pid'
$stdoutLog = Join-Path $scriptDir 'poller.out.log'
$stderrLog = Join-Path $scriptDir 'poller.err.log'

if (-not (Test-Path $pidFile)) {
    Write-Host 'Poller status: stopped'
    exit 0
}

$pidValue = (Get-Content $pidFile | Select-Object -First 1).Trim()
if (-not $pidValue) {
    Remove-Item $pidFile -ErrorAction SilentlyContinue
    Write-Host 'Poller status: stopped (stale PID file removed)'
    exit 0
}

try {
    $proc = Get-Process -Id ([int]$pidValue) -ErrorAction Stop
    Write-Host "Poller status: running (PID $($proc.Id))" -ForegroundColor Green
    Write-Host "Stdout Log: $stdoutLog"
    Write-Host "Stderr Log: $stderrLog"
}
catch {
    Remove-Item $pidFile -ErrorAction SilentlyContinue
    Write-Host 'Poller status: stopped (stale PID file removed)' -ForegroundColor Yellow
}
