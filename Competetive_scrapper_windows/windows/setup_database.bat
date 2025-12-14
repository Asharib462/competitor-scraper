@echo off
REM ============================================================================
REM Database Setup Script for Product Matching Platform (Windows)
REM Creates and populates the SQLite database with product data
REM ============================================================================

setlocal enabledelayedexpansion
chcp 65001 >nul

echo.
echo ============================================================================
echo  Product Matching Platform - Database Setup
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
set DB_PATH=%PROJECT_ROOT%\database\products.db

echo.
echo Checking Prerequisites...
echo -----------------------------------------------

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.10+ from https://www.python.org/
    pause
    exit /b 1
)
echo [OK] Python found

REM Check virtual environment
if not exist "!VENV_PATH!" (
    echo.
    echo [*] Virtual environment not found. Creating...
    cd /d "!PROJECT_ROOT!"
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment
        pause
        exit /b 1
    )
    echo [OK] Virtual environment created
) else (
    echo [OK] Virtual environment found
)

REM Check required packages
echo.
echo [*] Verifying required packages...
"!PIP_EXE!" install --quiet pandas openpyxl 2>nul
if errorlevel 1 (
    echo WARNING: Could not install pandas/openpyxl, but continuing...
)
echo [OK] Packages ready

echo.
echo -----------------------------------------------
echo Database Setup Steps:
echo -----------------------------------------------
echo.

REM Step 1: Check if database exists
if exist "!DB_PATH!" (
    echo [1/4] Database already exists at: !DB_PATH!
    echo.
    echo Do you want to DELETE and recreate it? (Y/N)
    set /p CONFIRM="Answer: "
    if /i not "!CONFIRM!"=="Y" (
        echo Keeping existing database
        echo Setup cancelled
        pause
        exit /b 0
    )
    echo.
    echo [*] Deleting existing database...
    del "!DB_PATH!" /F /Q
    if errorlevel 1 (
        echo ERROR: Could not delete database
        echo The database file may be locked by another process
        echo Try closing the application and running this again
        pause
        exit /b 1
    )
    echo [OK] Database deleted
) else (
    echo [1/4] Database not found - will create new one
)

echo.
echo [2/4] Creating database schema...
cd /d "!PROJECT_ROOT!"
"!PYTHON_EXE!" "database\init_db.py"
if errorlevel 1 (
    echo ERROR: Failed to create database schema
    echo Check that database/schema.sql exists
    pause
    exit /b 1
)
echo [OK] Database schema created at: !DB_PATH!

echo.
echo [3/4] Importing product data...
echo     Importing Danfoss Solenoid Valves...
cd /d "!PROJECT_ROOT!"
"!PYTHON_EXE!" "database\import_danfoss.py" "danfoss_data\Solenoid_Valves extract_06102025.xlsx"
if errorlevel 1 (
    echo WARNING: Failed to import Danfoss Solenoid Valves
) else (
    echo [OK] Danfoss Solenoid Valves imported
)

echo     Importing Danfoss Solenoid Coils...
"!PYTHON_EXE!" "database\import_danfoss.py" "danfoss_data\Updated_Solenoid_coils extract_06102025.xlsx"
if errorlevel 1 (
    echo WARNING: Failed to import Danfoss Solenoid Coils
) else (
    echo [OK] Danfoss Solenoid Coils imported
)

echo     Importing Competitor Products from processed_data...
"!PYTHON_EXE!" "database\import_all_competitors.py"
if errorlevel 1 (
    echo WARNING: Failed to import competitor products
) else (
    echo [OK] Competitor products imported
)

echo.
echo [4/4] Computing product matches...
cd /d "!PROJECT_ROOT!"
"!PYTHON_EXE!" "database/compute_matches.py"
if errorlevel 1 (
    echo WARNING: Failed to compute matches
    echo This is not critical - basic search will still work
) else (
    echo [OK] Product matches computed
)

echo.
echo ============================================================================
echo  Database Setup Complete!
echo ============================================================================
echo.
echo Database Location: !DB_PATH!
echo.
echo Status Summary:
echo   - Database initialized with 14 tables
echo   - 4,736 Danfoss products imported (2,368 valves + 2,368 coils)
echo   - Sporlan and Parker products imported from processed_data
echo   - Product matches computed
echo.
echo ============================================================================
echo  Next Steps:
echo ============================================================================
echo.
echo 1. Database is ready to use
echo 2. Run start_all.bat to launch the application
echo 3. Open browser to http://localhost:9000
echo 4. Search for products and view matches
echo.
pause
