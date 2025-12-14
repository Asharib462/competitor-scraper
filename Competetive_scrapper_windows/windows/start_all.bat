@echo off
REM ============================================================================
REM Complete Setup and Launch Script for Product Matching Platform (Windows)
REM This script sets up the environment and launches both backend and frontend
REM ============================================================================

setlocal enabledelayedexpansion

echo.
echo ============================================================================
echo  Product Matching Platform - Windows Complete Setup and Launch
echo ============================================================================
echo.

REM Get the directory where this script is located (windows folder)
set SCRIPT_DIR=%~dp0
REM Get parent directory (project root) by going up from current location
pushd "%SCRIPT_DIR%.." >nul
set PROJECT_ROOT=%cd%
popd >nul

REM Virtual environment is at project root level
set VENV_PATH=%PROJECT_ROOT%\.venv
set PYTHON_EXE=%VENV_PATH%\Scripts\python.exe
set PIP_EXE=%VENV_PATH%\Scripts\pip.exe

echo [1/6] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.10+ from https://www.python.org/
    pause
    exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo [✓] Python !PYTHON_VERSION! found

echo.
echo [2/6] Checking Virtual Environment...
if not exist "!VENV_PATH!" (
    echo.
    echo [*] Virtual environment not found. Creating...
    cd /d "!PROJECT_ROOT!\..\"
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment
        pause
        exit /b 1
    )
    echo [✓] Virtual environment created at !VENV_PATH!
) else (
    echo [✓] Virtual environment found
)

echo.
echo [3/6] Installing required Python packages...
echo    - google-generativeai (Gemini Vision API)
echo    - Pillow (Image processing)
echo    - python-multipart (File uploads)
echo    - fastapi (Web framework)
echo    - uvicorn (ASGI server)
echo    - pandas (Data processing)
"!PIP_EXE!" install --quiet google-generativeai Pillow python-multipart fastapi uvicorn pandas requests 2>nul
if errorlevel 1 (
    echo ERROR: Failed to install packages
    echo Try running: !PIP_EXE! install google-generativeai Pillow python-multipart fastapi uvicorn pandas requests
    pause
    exit /b 1
)
echo [✓] All packages installed successfully

echo.
echo [4/6] Configuring Gemini API Key...
if exist "!PROJECT_ROOT!\gemini_config.py" (
    for /f "tokens=*" %%A in ('type "!PROJECT_ROOT!\gemini_config.py" ^| find "="') do (
        set "KEY_LINE=%%A"
        if not "!KEY_LINE:YOUR_API_KEY_HERE=!"=="!KEY_LINE!" (
            echo [!] API key NOT configured - image upload will not work
            echo [*] Edit this file to add your API key:
            echo    !PROJECT_ROOT!\gemini_config.py
            echo.
        ) else (
            echo [✓] Gemini API Key configured
        )
    )
) else (
    echo [!] WARNING: gemini_config.py not found
    echo [*] Creating template...
    (
        echo # Gemini API Configuration
        echo # Add your API key from https://ai.google.dev/
        echo GEMINI_API_KEY = "YOUR_API_KEY_HERE"
    ) > "!PROJECT_ROOT!\gemini_config.py"
    echo [*] Created: !PROJECT_ROOT!\gemini_config.py
    echo [*] Please add your API key there
)

echo.
echo [5/6] Starting Backend API Server on port 8003...
start "Backend API - Product Matching" cmd /k "title Backend API Server && cd /d "!PROJECT_ROOT!" && "!PYTHON_EXE!" run_api.py"
if errorlevel 1 (
    echo ERROR: Failed to start API
    pause
    exit /b 1
)
echo [✓] Backend API starting...
timeout /t 4 /nobreak >nul

echo.
echo [6/6] Starting Frontend Server on port 9000...
start "Frontend Server - Product Matching" cmd /k "title Frontend Server && cd /d "!PROJECT_ROOT!\frontend" && "!PYTHON_EXE!" -m http.server 9000"
if errorlevel 1 (
    echo ERROR: Failed to start frontend
    pause
    exit /b 1
)
echo [✓] Frontend server starting...
timeout /t 2 /nobreak >nul

echo.
echo ============================================================================
echo  Setup Complete!
echo ============================================================================
echo.
echo [✓] Both servers are now running in separate windows
echo.
echo Frontend URL: http://localhost:9000/spec-search.html
echo API URL:     http://localhost:8003
echo API Docs:    http://localhost:8003/docs
echo.
echo Opening browser in 3 seconds...
timeout /t 3 /nobreak >nul

REM Open the frontend in default browser
start http://localhost:9000/spec-search.html

echo.
echo ============================================================================
echo  Important Notes
echo ============================================================================
echo.
echo - Two new windows will open:
echo   1. Backend API Server (port 8003)
echo   2. Frontend Server (port 9000)
echo.
echo - Keep both windows open while using the application
echo - Close either window to stop that server
echo - Use Ctrl+C to stop a server from the command window
echo.
echo - If image upload doesn't work:
echo   1. Make sure gemini_config.py has your API key
echo   2. Restart this script
echo.
pause
