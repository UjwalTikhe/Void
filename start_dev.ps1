##############################################################
#  DataMentor AI — One-Click Dev Startup Script
#  Usage:  cd d:\Capstone\Datamentor-AI\Project
#          .\start_dev.ps1
##############################################################

$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host ""
Write-Host "====================================" -ForegroundColor Cyan
Write-Host "   DataMentor AI — Dev Launcher"      -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan
Write-Host ""

# ── 1. Check Docker Desktop ──────────────────────────────────
Write-Host "[1/4] Checking Docker Desktop..." -ForegroundColor Yellow
$dockerRunning = $false
try {
    $null = docker info 2>&1
    if ($LASTEXITCODE -eq 0) { $dockerRunning = $true }
} catch { }

if (-not $dockerRunning) {
    Write-Host "  Docker Desktop is NOT running. Starting it now..." -ForegroundColor Red
    Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe" -ErrorAction SilentlyContinue
    Write-Host "  Waiting for Docker to become ready (this can take 30-60 seconds)..." -ForegroundColor DarkYellow
    $attempts = 0
    while ($attempts -lt 60) {
        Start-Sleep -Seconds 3
        $attempts++
        try {
            $null = docker info 2>&1
            if ($LASTEXITCODE -eq 0) {
                $dockerRunning = $true
                break
            }
        } catch { }
        Write-Host "  ... still waiting ($($attempts * 3)s)" -ForegroundColor DarkGray
    }
    if (-not $dockerRunning) {
        Write-Host "  ERROR: Docker Desktop did not start in time. Please start it manually and re-run." -ForegroundColor Red
        exit 1
    }
}
Write-Host "  Docker Desktop is running." -ForegroundColor Green

# ── 2. Check/Start Ollama ────────────────────────────────────
Write-Host ""
Write-Host "[2/4] Checking Ollama..." -ForegroundColor Yellow
$ollamaProc = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
if (-not $ollamaProc) {
    $ollamaExe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
    if (Test-Path $ollamaExe) {
        Write-Host "  Starting Ollama..." -ForegroundColor DarkYellow
        Start-Process $ollamaExe -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 4
        Write-Host "  Ollama started." -ForegroundColor Green
    } else {
        Write-Host "  WARNING: Ollama not found at $ollamaExe. LLM features won't work." -ForegroundColor Red
        Write-Host "  Install from https://ollama.com/download" -ForegroundColor DarkGray
    }
} else {
    Write-Host "  Ollama is already running." -ForegroundColor Green
}

# ── 3. Pull model if needed ──────────────────────────────────
Write-Host ""
Write-Host "[3/4] Ensuring llama3.2 model is available..." -ForegroundColor Yellow
try {
    $models = & ollama list 2>&1
    if ($models -match "llama3.2") {
        Write-Host "  llama3.2 model found." -ForegroundColor Green
    } else {
        Write-Host "  Pulling llama3.2:latest (first time only, ~2 GB)..." -ForegroundColor DarkYellow
        & ollama pull llama3.2:latest
        Write-Host "  Model pulled." -ForegroundColor Green
    }
} catch {
    Write-Host "  WARNING: Could not check Ollama models. Make sure Ollama is running." -ForegroundColor Red
}

# ── 4. Start all services via Docker Compose ─────────────────
Write-Host ""
Write-Host "[4/4] Starting all services with Docker Compose..." -ForegroundColor Yellow
Write-Host "  Services: MongoDB, Redis, Qdrant, Backend, Worker, Frontend" -ForegroundColor DarkGray
Write-Host ""
Set-Location $ProjectDir
docker compose up --build -d

Write-Host ""
Write-Host "====================================" -ForegroundColor Green
Write-Host "   All services starting up!"        -ForegroundColor Green
Write-Host "====================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Frontend :  http://localhost:3000"  -ForegroundColor Cyan
Write-Host "  Backend  :  http://localhost:8000"  -ForegroundColor Cyan
Write-Host "  API Docs :  http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "  MongoDB  :  localhost:27017"        -ForegroundColor DarkGray
Write-Host "  Redis    :  localhost:6379"          -ForegroundColor DarkGray
Write-Host "  Qdrant   :  localhost:6333"          -ForegroundColor DarkGray
Write-Host ""
Write-Host "  View logs:  docker compose logs -f" -ForegroundColor DarkYellow
Write-Host "  Stop all :  docker compose down"    -ForegroundColor DarkYellow
Write-Host ""

# ── Wait for backend health ──────────────────────────────────
Write-Host "Waiting for backend to be ready..." -ForegroundColor Yellow
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 3
    try {
        $resp = Invoke-WebRequest -Uri "http://localhost:8000/docs" -UseBasicParsing -TimeoutSec 3 -ErrorAction SilentlyContinue
        if ($resp.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch { }
    Write-Host "  ... waiting ($($i * 3)s)" -ForegroundColor DarkGray
}

if ($ready) {
    Write-Host ""
    Write-Host "Backend is READY! Open http://localhost:3000 in your browser." -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host ""
    Write-Host "Backend is still starting. Run 'docker compose logs -f backend' to check." -ForegroundColor Yellow
    Write-Host ""
}
