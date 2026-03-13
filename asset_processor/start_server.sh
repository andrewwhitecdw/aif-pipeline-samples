#!/bin/bash
# AIF Asset Processor - Start Server (Linux/Mac)

echo "======================================================================"
echo "AIF Asset Processor - Web Server"
echo "======================================================================"
echo

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
REPO_ROOT="$( cd "$SCRIPT_DIR/.." && pwd )"

# Check if we're already in a venv
python3 -c "import sys; sys.exit(0 if sys.prefix != sys.base_prefix else 1)" &> /dev/null
if [ $? -ne 0 ]; then
    # Not in a venv — try to find and activate one automatically
    if [ -f "$REPO_ROOT/venv/bin/activate" ]; then
        echo "Activating venv from $REPO_ROOT/venv ..."
        source "$REPO_ROOT/venv/bin/activate"
    elif [ -f "$REPO_ROOT/.venv/bin/activate" ]; then
        echo "Activating venv from $REPO_ROOT/.venv ..."
        source "$REPO_ROOT/.venv/bin/activate"
    else
        echo "ERROR: No virtual environment found at:"
        echo "  $REPO_ROOT/venv"
        echo "  $REPO_ROOT/.venv"
        echo
        echo "Create one with:"
        echo "  cd $REPO_ROOT"
        echo "  python3 -m venv venv"
        echo "  source venv/bin/activate"
        echo "  pip install -r asset_processor/requirements.txt"
        echo
        read -p "Press Enter to continue without venv, or type Q to quit: " REPLY
        if [[ "$REPLY" =~ ^[Qq]$ ]]; then
            exit 1
        fi
    fi
fi

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed or not in PATH"
    exit 1
fi

# Check and install dependencies from requirements.txt
echo "Checking dependencies..."
python3 -c "import flask; import yaml; from ruamel.yaml import YAML" &> /dev/null
if [ $? -ne 0 ]; then
    echo "Installing dependencies from requirements.txt..."
    python3 -m pip install -r "$SCRIPT_DIR/requirements.txt"
    if [ $? -ne 0 ]; then
        echo
        echo "Failed to install dependencies. Please install manually:"
        echo "  pip install -r requirements.txt"
        exit 1
    fi
fi

echo
echo "Starting server..."
echo "Opening http://127.0.0.1:8080 in your browser"
echo "Press Ctrl+C to stop the server"
echo

# Open browser after a short delay (in background)
(sleep 2 && python3 -m webbrowser "http://127.0.0.1:8080") &

# Start server
python3 "$SCRIPT_DIR/server.py" "$@"
