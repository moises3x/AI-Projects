@echo off
REM ContextLink AI Application Launcher
REM This script runs the ContextLink AI application

echo ========================================
echo ContextLink AI - Meeting Intelligence
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH
    echo Please install Python 3.9+ from https://www.python.org
    echo Make sure to check "Add Python to PATH" during installation
    pause
    exit /b 1
)

REM Check if virtual environment exists
if not exist "venv" (
    echo [SETUP] Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment
        pause
        exit /b 1
    )
    echo [SETUP] Virtual environment created
)

REM Activate virtual environment
echo [SETUP] Activating virtual environment...
call venv\Scripts\activate.bat

REM Install/update requirements
echo [SETUP] Checking dependencies...
pip install -q -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies
    pause
    exit /b 1
)

echo [SETUP] Setup complete!
echo.
echo [INFO] Starting ContextLink AI...
echo.

REM Run the application
python src/ui_main.py

REM If we get here, the app closed
echo.
echo ContextLink AI has closed.
pause
