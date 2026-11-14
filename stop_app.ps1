# SEAPP 2026 graceful shutdown
# Usage:
#   .\stop_app.ps1              # stop the backend, then Milvus (data is flushed to disk)
#   .\stop_app.ps1 -KeepMilvus  # stop only the backend
# Run this before unplugging a USB drive, shutting down or moving the project folder.
param(
    [switch]$KeepMilvus
)

$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot

Write-Host "[1/2] Stopping the backend (port 9090)..." -ForegroundColor Magenta
$listeners = Get-NetTCPConnection -LocalPort 9090 -State Listen -ErrorAction SilentlyContinue
if ($listeners) {
    # Stop-Process ends the server abruptly, so ask it to write pending Milvus data to disk first.
    try {
        Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:9090/api/admin/flush" -TimeoutSec 60 | Out-Null
        Write-Host "      Milvus data flushed." -ForegroundColor Green
    } catch {
        Write-Host "      Could not flush Milvus (is it down already?): $($_.Exception.Message)" -ForegroundColor Yellow
    }
    foreach ($procId in ($listeners | Select-Object -ExpandProperty OwningProcess -Unique)) {
        $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($proc -and $proc.ProcessName -match "python") {
            Stop-Process -Id $procId -ErrorAction SilentlyContinue
            Write-Host "      Stopped python (PID $procId)." -ForegroundColor Green
        } elseif ($proc) {
            Write-Host "      Port 9090 is used by '$($proc.ProcessName)', not stopping it." -ForegroundColor Yellow
        }
    }
    Start-Sleep -Seconds 2
} else {
    Write-Host "      Backend is not running." -ForegroundColor Gray
}

if ($KeepMilvus) {
    Write-Host "[2/2] Milvus left running (-KeepMilvus)." -ForegroundColor Yellow
    return
}

Write-Host "[2/2] Stopping Milvus (docker compose stop, up to 60 s per service)..." -ForegroundColor Magenta
if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker compose stop
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Done. It is now safe to shut down or unplug the drive." -ForegroundColor Green
    } else {
        Write-Host "docker compose stop failed. Is Docker Desktop running?" -ForegroundColor Red
    }
} else {
    Write-Host "      Docker not found in PATH." -ForegroundColor Yellow
}
