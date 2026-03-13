@echo off
setlocal enabledelayedexpansion
REM AIF Asset Processor - Start Server (Windows)

echo ======================================================================
echo AIF Asset Processor - Web Server
echo ======================================================================
echo.

REM Check if we're already in a venv
python -c "import sys; sys.exit(0 if sys.prefix != sys.base_prefix else 1)" >nul 2>&1
if errorlevel 1 (
    REM Not in a venv — try to find and activate one automatically
    REM Look relative to this script: asset_processor\..\venv
    set "SCRIPT_DIR=%~dp0"
    set "REPO_ROOT=%SCRIPT_DIR%.."

    if exist "%REPO_ROOT%\venv\Scripts\activate.bat" (
        echo Activating venv from %REPO_ROOT%\venv ...
        call "%REPO_ROOT%\venv\Scripts\activate.bat"
    ) else if exist "%REPO_ROOT%\.venv\Scripts\activate.bat" (
        echo Activating venv from %REPO_ROOT%\.venv ...
        call "%REPO_ROOT%\.venv\Scripts\activate.bat"
    ) else (
        echo ERROR: No virtual environment found at:
        echo   %REPO_ROOT%\venv
        echo   %REPO_ROOT%\.venv
        echo.
        echo Create one with:
        echo   cd %REPO_ROOT%
        echo   python -m venv venv
        echo   venv\Scripts\activate
        echo   pip install -r asset_processor\requirements.txt
        echo.
        set /p "CONTINUE=Press Enter to continue without venv, or type Q to quit: "
        if /i "!CONTINUE!"=="Q" exit /b 1
        if /i "!CONTINUE!"=="q" exit /b 1
    )
)

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed or not in PATH
    pause
    exit /b 1
)

REM Check and install dependencies from requirements.txt
echo Checking dependencies...
python -c "import flask; import yaml; from ruamel.yaml import YAML" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies from requirements.txt...
    python -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 (
        echo.
        echo Failed to install dependencies. Please install manually:
        echo   pip install -r requirements.txt
        pause
        exit /b 1
    )
)

echo.
echo Starting server...
echo Opening http://127.0.0.1:8080 in your browser
echo Press Ctrl+C to stop the server
echo.

REM Open browser after a short delay (in background)
start "" /b cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8080"

REM Start server
python "%~dp0server.py" %*

pause
