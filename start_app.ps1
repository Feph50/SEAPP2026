# SEAPP 2026 Multimodal Video Retrieval Launcher
# Usage:
#   .\start_app.ps1            # start Milvus, wait until ready, start backend, open browser
#   .\start_app.ps1 -Kiosk     # same, but open Edge full screen (exhibition booth)
#   .\start_app.ps1 -NoBrowser # do not open a browser
param(
    [switch]$Kiosk,
    [switch]$NoBrowser,
    [int]$MilvusTimeoutSec = 120
)

$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " SEAPP 2026: Multimodal Video Retrieval System" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Cyan

function Test-Port([string]$HostName, [int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $task = $client.ConnectAsync($HostName, $Port)
        return ($task.Wait(1000) -and $client.Connected)
    } catch {
        return $false
    } finally {
        $client.Dispose()
    }
}

# 1. Milvus
if (Get-Command docker -ErrorAction SilentlyContinue) {
    Write-Host "[1/3] Starting Milvus (docker compose up -d)..." -ForegroundColor Magenta
    docker compose up -d
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Docker failed. Is Docker Desktop running?" -ForegroundColor Red
    }
} else {
    Write-Host "[1/3] Docker not found in PATH, assuming Milvus runs elsewhere." -ForegroundColor Yellow
}

Write-Host "      Waiting for Milvus on port 19530 (max $MilvusTimeoutSec s)..." -ForegroundColor Gray
$deadline = (Get-Date).AddSeconds($MilvusTimeoutSec)
while (-not (Test-Port "127.0.0.1" 19530)) {
    if ((Get-Date) -gt $deadline) {
        Write-Host "Milvus is not reachable. The app will start, but search will fail until Milvus is up." -ForegroundColor Red
        break
    }
    Start-Sleep -Seconds 2
}
if (Test-Port "127.0.0.1" 19530) { Write-Host "      Milvus is up." -ForegroundColor Green }

# 2. Open the browser once the backend answers /api/health (models take a while to load).
if (-not $NoBrowser) {
    Write-Host "[2/3] Browser will open when the backend is ready..." -ForegroundColor Magenta
    $kioskFlag = [bool]$Kiosk
    Start-Job -ArgumentList $kioskFlag -ScriptBlock {
        param($useKiosk)
        for ($i = 0; $i -lt 300; $i++) {
            try {
                $r = Invoke-WebRequest -Uri "http://127.0.0.1:9090/api/health" -UseBasicParsing -TimeoutSec 2
                if ($r.StatusCode -eq 200) { break }
            } catch { }
            Start-Sleep -Seconds 2
        }
        if ($useKiosk) {
            Start-Process "msedge" -ArgumentList "--kiosk", "http://localhost:9090", "--edge-kiosk-type=fullscreen"
        } else {
            Start-Process "http://localhost:9090"
        }
    } | Out-Null
}

# 3. Backend (foreground; Ctrl+C to stop)
Write-Host "[3/3] Starting backend at http://localhost:9090 (status: http://localhost:9090/status.html)" -ForegroundColor Magenta
# Use the project's virtual environment (created by setup.ps1) when it exists.
$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) { & $venvPython -m backend.server } else { python -m backend.server }
