$ErrorActionPreference = "Stop"
Write-Host "Building frontend..." -ForegroundColor Green
Set-Location "$PSScriptRoot\frontend"
npm run build
Set-Location "$PSScriptRoot"
Write-Host "Starting MindSpace AI Agent at http://127.0.0.1:8000 ..." -ForegroundColor Green
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
