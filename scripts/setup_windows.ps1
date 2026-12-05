$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "Checking Python and Node.js..." -ForegroundColor Cyan
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    throw "Python 3.11+ was not found on PATH. Install Python from https://www.python.org/downloads/."
}
& python --version

$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
$npmCmd = Get-Command npm -ErrorAction SilentlyContinue
if (-not $nodeCmd -or -not $npmCmd) {
    throw "Node.js and npm are required for the frontend. Install Node.js LTS from https://nodejs.org/."
}
& node --version
& npm --version

$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment in .venv..." -ForegroundColor Cyan
    & python -m venv .venv
}

Write-Host "Installing Python dependencies..." -ForegroundColor Cyan
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r requirements.txt

Write-Host "Installing frontend dependencies..." -ForegroundColor Cyan
Push-Location (Join-Path $Root "frontend")
try {
    & npm install
} finally {
    Pop-Location
}

Write-Host "Checking conversion capabilities..." -ForegroundColor Cyan
& $venvPython (Join-Path $Root "scripts\check_dependencies.py")
$depExit = $LASTEXITCODE
if ($depExit -eq 2) {
    throw "Required Python dependencies failed verification."
}

Write-Host ""
Write-Host "Setup complete. Optional external tools (install manually if needed):" -ForegroundColor Green
Write-Host "  - FFmpeg / ffprobe (audio & video): https://ffmpeg.org/download.html"
Write-Host "  - LibreOffice (DOC, XLS, PPT, ODT, ODS, ODP): https://www.libreoffice.org/download/"
Write-Host "  - Pandoc (extra document routes): https://pandoc.org/installing.html"
Write-Host "  - 7-Zip (optional CLI; py7zr already covers .7z when installed): https://www.7-zip.org/"
