Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $scriptDir 'poller.pid'

if (-not (Test-Path $pidFile)) {
    Write-Host 'Poller is not running.' -ForegroundColor Yellow
    exit 0
}

$pidValue = (Get-Content $pidFile | Select-Object -First 1).Trim()
if (-not $pidValue) {
    Remove-Item $pidFile -ErrorAction SilentlyContinue
    Write-Host 'Removed empty PID file.' -ForegroundColor Yellow
    exit 0
}

try {
    $proc = Get-Process -Id ([int]$pidValue) -ErrorAction Stop
    Stop-Process -Id $proc.Id
    Write-Host "Poller stopped. PID: $($proc.Id)" -ForegroundColor Green
}
catch {
    Write-Host "No running poller found for PID $pidValue. Cleaning up stale PID file." -ForegroundColor Yellow
}

Remove-Item $pidFile -ErrorAction SilentlyContinue
