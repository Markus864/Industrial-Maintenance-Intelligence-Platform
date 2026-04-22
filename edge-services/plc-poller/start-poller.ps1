Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $scriptDir 'poller.pid'
$stdoutLog = Join-Path $scriptDir 'poller.out.log'
$stderrLog = Join-Path $scriptDir 'poller.err.log'
$pollerScript = Join-Path $scriptDir 'poller.py'

function Get-PollerProcess {
    if (-not (Test-Path $pidFile)) {
        return $null
    }

    $pidValue = (Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
    if (-not $pidValue) {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
        return $null
    }

    try {
        $proc = Get-Process -Id ([int]$pidValue) -ErrorAction Stop
        return $proc
    }
    catch {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
        return $null
    }
}

function Resolve-PythonExe {
    $candidates = @(
        $env:PYTHON_EXE
    ) | Where-Object { $_ }

    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) {
            return $candidate
        }
    }

    $command = Get-Command python -ErrorAction SilentlyContinue
    if ($command) {
        return $command.Source
    }

    throw 'No usable python executable found. Set $env:PYTHON_EXE or install Python.'
}

$existing = Get-PollerProcess
if ($existing) {
    Write-Host "Poller already running. PID: $($existing.Id)" -ForegroundColor Yellow
    Write-Host "Logs: $stdoutLog"
    exit 0
}

$pythonExe = Resolve-PythonExe

$process = Start-Process `
    -FilePath $pythonExe `
    -ArgumentList 'poller.py' `
    -WorkingDirectory $scriptDir `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog `
    -PassThru `
    -WindowStyle Hidden

Set-Content -Path $pidFile -Value $process.Id -Encoding ASCII

Write-Host "Poller started." -ForegroundColor Green
Write-Host "PID: $($process.Id)"
Write-Host "Working Directory: $scriptDir"
Write-Host "Stdout Log: $stdoutLog"
Write-Host "Stderr Log: $stderrLog"
