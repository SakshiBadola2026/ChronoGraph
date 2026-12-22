# Launch the ChronoGraph React frontend (and start Ollama if available)
Write-Host "Starting ChronoGraph frontend at http://localhost:3000 ..." -ForegroundColor Cyan

if (Get-Command ollama -ErrorAction SilentlyContinue) {
    $ollamaUp = $false
    try {
        $null = Invoke-WebRequest -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 -ErrorAction Stop
        $ollamaUp = $true
    } catch {}
    if (-not $ollamaUp) {
        $env:OLLAMA_KEEP_ALIVE = "15m"
        Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
        Write-Host "Started local Ollama server in background." -ForegroundColor DarkGray
    }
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
