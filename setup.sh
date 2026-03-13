#!/usr/bin/env bash
# AIF Pipeline Samples - Setup Script (Linux/macOS)
# Installs uv, sets the environment variable, and runs uv sync to create the
# virtual environment and install all dependencies (CLI + Asset Processor).
#
# Usage:
#   ./setup.sh

set -e

echo ""
echo "=== AIF Pipeline Samples Setup ==="

# Install uv if not present
echo ""
echo "[1/3] Checking uv..."
if ! command -v uv >/dev/null 2>&1; then
    echo "  uv not found -- installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
    if ! command -v uv >/dev/null 2>&1; then
        echo "ERROR: uv installation failed. Install manually: https://docs.astral.sh/uv/getting-started/installation/"
        exit 1
    fi
fi
echo "  $(uv --version)"

# Set environment variable
echo ""
echo "[2/3] Setting AIF_PIPELINE_SAMPLES_ROOT..."
REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
export AIF_PIPELINE_SAMPLES_ROOT="$REPO_ROOT"
echo "  $REPO_ROOT"

SHELL_RC=""
if [ -f "$HOME/.zshrc" ]; then
    SHELL_RC="$HOME/.zshrc"
elif [ -f "$HOME/.bashrc" ]; then
    SHELL_RC="$HOME/.bashrc"
fi

if [ -n "$SHELL_RC" ]; then
    if ! grep -q "AIF_PIPELINE_SAMPLES_ROOT" "$SHELL_RC" 2>/dev/null; then
        echo "export AIF_PIPELINE_SAMPLES_ROOT=\"$REPO_ROOT\"" >> "$SHELL_RC"
        echo "  Added to $SHELL_RC"
    else
        echo "  Already in $SHELL_RC"
    fi
fi

# Sync workspace — creates venv, installs CLI (editable) + Asset Processor deps
echo ""
echo "[3/3] Running uv sync (venv + all dependencies)..."
cd "$REPO_ROOT"
uv sync
echo "  Verifying CLI..."
uv run aif-pipeline --version

echo ""
echo "=== Setup Complete ==="
echo ""
echo "--- To Start the Asset Processor ---"
echo "  uv run python asset_processor/server.py"
echo "  Then open http://127.0.0.1:8080"
echo ""
echo "  The server locks this terminal while it runs."
echo "  Press Ctrl+C to stop it."
echo "  To run CLI commands at the same time, open a second"
echo "  terminal and cd to this repo root."
echo ""
echo "--- Next Time ---"
echo "To get back up and running:"
echo ""
echo "  cd $REPO_ROOT"
echo "  uv run python asset_processor/server.py"
echo "  # Open http://127.0.0.1:8080"
echo ""
echo "  No reinstall needed. The server picks up where you left off."
echo ""
echo "--- CLI ---"
echo "  uv run aif-pipeline --help"
echo ""
