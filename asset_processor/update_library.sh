#!/bin/bash
# AIF Asset Processor - Library Updater (Linux/Mac)
#
# This script updates the processor library from your Kit installation.
# It reads the Kit path from your aif-pipeline config.yaml

echo "======================================================================"
echo "AIF Asset Processor - Library Updater"
echo "======================================================================"
echo

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed or not in PATH"
    echo "Please install Python 3.8+ and try again"
    exit 1
fi

# Check if PyYAML is installed
python3 -c "import yaml" &> /dev/null
if [ $? -ne 0 ]; then
    echo "Installing required dependency: PyYAML"
    python3 -m pip install pyyaml
    if [ $? -ne 0 ]; then
        echo "Error: Failed to install PyYAML"
        exit 1
    fi
fi

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Run the updater
python3 "$SCRIPT_DIR/update_library.py" "$@"

if [ $? -ne 0 ]; then
    echo
    echo "Update failed. See error above."
    exit 1
fi

echo
echo "======================================================================"
echo "Update complete! Refresh your browser to see the updated library."
echo "======================================================================"
