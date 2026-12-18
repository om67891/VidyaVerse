# Reproducible startup script for VidyaVerse (Windows / School LAN)
param(
    [switch]$DevMode
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

if (Get-NetTCPConnection -State Listen -LocalPort 8000,3000 -ErrorAction SilentlyContinue) {
    throw "Port 8000 or 3000 is already occupied. Check the running instance."
}
if (-not $DevMode -and -not (Test-Path "$Root/frontend/.next/BUILD_ID")) {
    throw "Build the frontend first with npm --prefix frontend run build"
}
$env:HF_HUB_OFFLINE = "1"
$env:OMP_NUM_THREADS = "2"
$env:ANONYMIZED_TELEMETRY = "False"
Write-Host "[1/3] Applying database migrations..."
& ".\.venv\Scripts\python.exe" -c "from backend.database.migrations import apply_pending_migrations; print('Migrations:', apply_pending_migrations())"

if ($LASTEXITCODE -ne 0) { throw "Database initialization failed." }
Write-Host "[2/3] Starting FastAPI Backend (127.0.0.1:8000)..."
$BackendProc = Start-Process -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "-m uvicorn backend.main:app --host 127.0.0.1 --port 8000" -PassThru -WindowStyle Hidden

Write-Host "[3/3] Starting Next.js Frontend (127.0.0.1:3000)..."
if ($DevMode) {
    $FrontendCmd = "npm run dev -- -H 127.0.0.1 -p 3000"
} else {
    $FrontendCmd = "npm run start -- -H 127.0.0.1 -p 3000"
}
$FrontendProc = Start-Process -WorkingDirectory "$Root\frontend" -FilePath "cmd.exe" -ArgumentList "/c $FrontendCmd" -PassThru -WindowStyle Hidden

Write-Host "VidyaVerse started: Backend PID=$($BackendProc.Id), Frontend PID=$($FrontendProc.Id)"
Write-Host "Open http://localhost:3000"
