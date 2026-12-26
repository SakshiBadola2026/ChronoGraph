# Launch the ChronoGraph FastAPI Graph API + React Vis.js Frontend (http://localhost:3000)
Write-Host "Starting ChronoGraph Graph API (port 8000) & React UI (port 3000)..." -ForegroundColor Cyan

# Start FastAPI backend if port 8000 is not already listening
$apiUp = $false
try {
    $null = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 2 -ErrorAction Stop
    $apiUp = $true
} catch {}

if (-not $apiUp) {
    Start-Process -FilePath "python" -ArgumentList "-B", "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
    Write-Host "Started FastAPI Graph API on http://127.0.0.1:8000" -ForegroundColor DarkGray
}

Push-Location "$PSScriptRoot\frontend"
try {
    if (-not (Test-Path "node_modules")) {
        npm install
    }
    npm run dev
} finally {
    Pop-Location
}
