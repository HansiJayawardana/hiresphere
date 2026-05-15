# HireSphere — backend + database in Docker
# API: http://localhost:8080
# Frontend still runs locally: .\START_FRONTEND.bat

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$useDdb = $args -contains "-DynamoDB"
if ($useDdb) {
    Write-Host "Starting with DynamoDB Local (assignment-style)..." -ForegroundColor Cyan
    docker compose -f docker-compose.yml -f docker-compose.dynamodb.yml up --build
} else {
    Write-Host "Starting with SQLite volumes (default)..." -ForegroundColor Cyan
    docker compose up --build
}
