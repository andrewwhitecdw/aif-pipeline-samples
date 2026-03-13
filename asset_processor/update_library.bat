@echo off
REM AIF Asset Processor - Library Updater (Windows)
REM
REM This script updates the processor library from your Kit installation.
REM It reads the Kit path from your aif-pipeline config.yaml

echo ======================================================================
echo AIF Asset Processor - Library Updater
echo ======================================================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed or not in PATH
    echo Please install Python 3.8+ and try again
    pause
    exit /b 1
)

REM Check if PyYAML is installed
python -c "import yaml" >nul 2>&1
if errorlevel 1 (
    echo Installing required dependency: PyYAML
    python -m pip install pyyaml
    if errorlevel 1 (
        echo Error: Failed to install PyYAML
        pause
        exit /b 1
    )
)

REM Run the updater
python "%~dp0update_library.py" %*

if errorlevel 1 (
    echo.
    echo Update failed. See error above.
    pause
    exit /b 1
)

echo.
echo ======================================================================
echo Update complete! Refresh your browser to see the updated library.
echo ======================================================================
pause
