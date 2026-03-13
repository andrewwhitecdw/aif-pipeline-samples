# AIF Pipeline Samples - Setup Script (Windows PowerShell)
# Installs uv, sets the environment variable, and runs uv sync to create the
# virtual environment and install all dependencies (CLI + Asset Processor).
#
# Usage:
#   .\setup.ps1

$ErrorActionPreference = "Stop"

Write-Host "`n=== AIF Pipeline Samples Setup ===" -ForegroundColor Green

# Install uv if not present
Write-Host "`n[1/3] Checking uv..." -ForegroundColor Cyan
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "  uv not found -- installing..."
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "User") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Host "ERROR: uv installation failed. Install manually: https://docs.astral.sh/uv/getting-started/installation/" -ForegroundColor Red
        exit 1
    }
}
Write-Host "  $(uv --version)"

# Set environment variable
Write-Host "`n[2/3] Setting AIF_PIPELINE_SAMPLES_ROOT..." -ForegroundColor Cyan
$repoRoot = (Get-Location).Path
[System.Environment]::SetEnvironmentVariable('AIF_PIPELINE_SAMPLES_ROOT', $repoRoot, 'User')
$env:AIF_PIPELINE_SAMPLES_ROOT = $repoRoot
Write-Host "  $repoRoot"

# Sync workspace — creates venv, installs CLI (editable) + Asset Processor deps
Write-Host "`n[3/3] Running uv sync (venv + all dependencies)..." -ForegroundColor Cyan
uv sync
Write-Host "  Verifying CLI..."
uv run aif-pipeline --version

Write-Host "`n=== Setup Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "--- To Start the Asset Processor ---" -ForegroundColor Cyan
Write-Host "  uv run python asset_processor/server.py" -ForegroundColor Yellow
Write-Host "  Then open " -NoNewline; Write-Host "http://127.0.0.1:8080" -ForegroundColor Blue
Write-Host ""
Write-Host "  The server locks this terminal while it runs." -ForegroundColor Gray
Write-Host "  Press Ctrl+C to stop it." -ForegroundColor Gray
Write-Host "  To run CLI commands at the same time, open a second" -ForegroundColor Gray
Write-Host "  PowerShell window and cd to this repo root." -ForegroundColor Gray
Write-Host ""
Write-Host "--- Next Time ---" -ForegroundColor Green
Write-Host "To get back up and running:"
Write-Host ""
Write-Host "  cd $repoRoot" -ForegroundColor Yellow
Write-Host "  uv run python asset_processor/server.py" -ForegroundColor Yellow
Write-Host "  # Open http://127.0.0.1:8080" -ForegroundColor Yellow
Write-Host ""
Write-Host "  No reinstall needed. The server picks up where you left off." -ForegroundColor Gray
Write-Host ""
Write-Host "--- CLI ---" -ForegroundColor Cyan
Write-Host "  uv run aif-pipeline --help" -ForegroundColor Yellow
Write-Host ""
