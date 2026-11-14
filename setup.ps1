# SEAPP 2026 one-time setup for a new machine (Windows, Python 3.10, NVIDIA GPU recommended)
#
# Usage:
#   .\setup.ps1                  # create .venv, install pinned libraries, download models (~3.7 GB)
#   .\setup.ps1 -Python "C:\Python310\python.exe"
#   .\setup.ps1 -CpuOnly         # PyTorch CPU build (no NVIDIA GPU; much slower)
#   .\setup.ps1 -SkipModels      # do not download models (copy the models\ folder from another machine instead)
#   .\setup.ps1 -Recreate        # delete and rebuild .venv
#
# Afterwards: .\start_app.ps1   (start_app.ps1 uses .venv automatically)
param(
    [string]$Python = "python",
    [switch]$CpuOnly,
    [switch]$SkipModels,
    [switch]$Recreate
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Step($n, $text) { Write-Host "`n[$n] $text" -ForegroundColor Magenta }
function Ok($text) { Write-Host "    OK  $text" -ForegroundColor Green }
function Warn($text) { Write-Host "    !!  $text" -ForegroundColor Yellow }
function Fail($text) { Write-Host "    ERROR  $text" -ForegroundColor Red; exit 1 }

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " SEAPP 2026 setup" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Prerequisites
Step "1/5" "Checking prerequisites"
try { $pyVersion = (& $Python --version 2>&1) -join " " } catch { Fail "Python not found. Install Python 3.10 from python.org or pass -Python <path>." }
if ($pyVersion -notmatch "Python 3\.(10|11)\.") { Warn "$pyVersion found. The locked libraries were tested with Python 3.10." } else { Ok $pyVersion }
if (Get-Command ffmpeg -ErrorAction SilentlyContinue) { Ok "ffmpeg found" } else { Fail "ffmpeg not found in PATH. Install it (winget install Gyan.FFmpeg) and reopen the terminal." }
if (Get-Command docker -ErrorAction SilentlyContinue) { Ok "docker found (needed for Milvus)" } else { Warn "docker not found. Install Docker Desktop before running start_app.ps1." }
$hasGpu = [bool](Get-Command nvidia-smi -ErrorAction SilentlyContinue)
if ($hasGpu -and -not $CpuOnly) {
    $gpu = (& nvidia-smi --query-gpu=name,memory.total --format=csv,noheader) -join "; "
    Ok "GPU: $gpu"
} elseif (-not $CpuOnly) {
    Warn "No NVIDIA GPU detected, using the CPU build of PyTorch (slow). Use -CpuOnly to silence this."
    $CpuOnly = $true
}

# 2. Virtual environment
Step "2/5" "Creating the virtual environment (.venv)"
if ($Recreate -and (Test-Path ".venv")) { Remove-Item ".venv" -Recurse -Force }
if (-not (Test-Path ".venv\Scripts\python.exe")) { & $Python -m venv .venv; if ($LASTEXITCODE -ne 0) { Fail "Could not create .venv" } }
$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $venvPy -m pip install --upgrade pip --quiet
Ok ".venv ready"

# 3. Libraries
Step "3/5" "Installing PyTorch (this downloads about 3 GB the first time)"
$torchIndex = if ($CpuOnly) { "https://download.pytorch.org/whl/cpu" } else { "https://download.pytorch.org/whl/cu128" }
& $venvPy -m pip install torch==2.9.1 torchvision==0.24.1 torchaudio==2.9.1 --index-url $torchIndex
if ($LASTEXITCODE -ne 0) { Fail "PyTorch installation failed" }
Step "3/5" "Installing the other libraries (pinned versions from requirements.lock.txt)"
& $venvPy -m pip install -r requirements.lock.txt --no-deps
if ($LASTEXITCODE -ne 0) { Fail "Library installation failed" }
& $venvPy -m pip check
if ($LASTEXITCODE -ne 0) { Warn "pip check reported conflicts (see above)" } else { Ok "all libraries are consistent" }

# 4. Models
if ($SkipModels) {
    Step "4/5" "Skipping model download (-SkipModels)"
} else {
    Step "4/5" "Downloading models into models\huggingface (about 3.7 GB)"
    & $venvPy scripts\download_models.py
    if ($LASTEXITCODE -ne 0) { Fail "Some models could not be downloaded. Check the internet connection and run setup again." }
}

# 5. Final check
Step "5/5" "Final check"
& $venvPy -c "import torch; print('    torch', torch.__version__, '| CUDA available:', torch.cuda.is_available())"
if (-not $SkipModels) { & $venvPy scripts\download_models.py --check | Select-Object -Last 1 }
Write-Host "`nSetup finished. Next: .\start_app.ps1   (stop later with .\stop_app.ps1)" -ForegroundColor Green
