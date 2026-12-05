param(
    [switch]$Dev,
    [switch]$NoBrowser,
    [int]$Port = 8765
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "Virtual environment not found. Run .\scripts\setup_windows.ps1 first."
}

$distDir = Join-Path $Root "frontend\dist"
if (-not $Dev -and -not (Test-Path $distDir)) {
    Write-Host "Building production frontend bundle..." -ForegroundColor Cyan
    Push-Location (Join-Path $Root "frontend")
    try {
        & npm run build
    } finally {
        Pop-Location
    }
}

$backendProc = $null
$frontendProc = $null

try {
    $env:UFC_HOST = "127.0.0.1"
    $env:UFC_PORT = "$Port"
    Write-Host "Starting backend on http://127.0.0.1:$Port ..." -ForegroundColor Cyan
    $backendProc = Start-Process -FilePath $venvPython -ArgumentList @(
        "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "$Port"
    ) -PassThru -NoNewWindow

    $targetUrl = "http://127.0.0.1:$Port"
    if ($Dev) {
        Write-Host "Starting Vite dev server on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
        $frontendProc = Start-Process -FilePath "npm.cmd" -ArgumentList @("run", "dev") -WorkingDirectory (Join-Path $Root "frontend") -PassThru -NoNewWindow
        $targetUrl = "http://127.0.0.1:5173"
    }

    if (-not $NoBrowser) {
        Start-Sleep -Seconds 2
        Start-Process $targetUrl
    }

    Write-Host "Universal File Converter is running at $targetUrl. Press Ctrl+C to stop." -ForegroundColor Green
    while ($true) {
        if ($backendProc.HasExited) {
            throw "Backend process exited unexpectedly with code $($backendProc.ExitCode)."
        }
        if ($frontendProc -and $frontendProc.HasExited) {
            throw "Frontend dev server exited unexpectedly with code $($frontendProc.ExitCode)."
        }
        Start-Sleep -Milliseconds 500
    }
} finally {
    Write-Host "Stopping local servers..." -ForegroundColor Yellow
    if ($frontendProc -and -not $frontendProc.HasExited) {
        & taskkill /F /T /PID $frontendProc.Id 2>$null | Out-Null
    }
    if ($backendProc -and -not $backendProc.HasExited) {
        & taskkill /F /T /PID $backendProc.Id 2>$null | Out-Null
    }
}
