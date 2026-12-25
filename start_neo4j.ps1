# Start local portable Neo4j Community 5.26.0 on Windows using JDK 21
param(
    [ValidateSet("console", "start", "stop", "status")]
    [string]$Action = "console"
)

$ErrorActionPreference = "Stop"

$jdk = Get-ChildItem -Path "$env:ProgramFiles\Eclipse Adoptium\jdk-21*" -Directory -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $jdk) {
    throw "Eclipse Temurin JDK 21 was not found under $env:ProgramFiles\Eclipse Adoptium."
}

$neo4jHome = Get-ChildItem -Path "$env:LOCALAPPDATA\ChronoGraph\neo4j-community*" -Directory -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $neo4jHome) {
    throw "Portable Neo4j folder was not found under $env:LOCALAPPDATA\ChronoGraph."
}

$env:JAVA_HOME = $jdk
$env:NEO4J_HOME = $neo4jHome
$env:PATH = "$jdk\bin;$neo4jHome\bin;$env:PATH"

$confPath = Join-Path $neo4jHome "conf\neo4j.conf"
if (Test-Path $confPath) {
    $conf = Get-Content -Raw -Path $confPath
    if ($conf -notmatch "ChronoGraph Student Laptop Tuning") {
        Add-Content -Path $confPath -Value @"

# ChronoGraph Student Laptop Tuning
server.memory.heap.initial_size=256m
server.memory.heap.max_size=512m
server.memory.pagecache.size=256m
server.bolt.listen_address=127.0.0.1:7687
server.http.listen_address=127.0.0.1:7474
"@
    }
}

$adminBat = Join-Path $neo4jHome "bin\neo4j-admin.bat"
$neo4jBat = Join-Path $neo4jHome "bin\neo4j.bat"
$initMarker = Join-Path $neo4jHome ".chronograph_auth_initialized"
$password = if ($env:NEO4J_PASSWORD) { $env:NEO4J_PASSWORD } else { "chronograph123" }

if (-not (Test-Path $initMarker)) {
    & $adminBat dbms set-initial-password $password
    if ($LASTEXITCODE -ne 0) { throw "Failed to set initial Neo4j password." }
    Set-Content -Path $initMarker -Value "initialized"
}

Write-Host "Running Neo4j ($Action) from $neo4jHome ..." -ForegroundColor Cyan
& $neo4jBat $Action
