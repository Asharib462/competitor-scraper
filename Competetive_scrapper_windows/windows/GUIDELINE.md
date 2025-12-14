# Path Configuration Guide for Batch Files

This guide explains how to update paths in the batch files (`.bat`) to work on your system.

## Understanding the Path Setup

The batch files use **relative paths** that are automatically calculated based on the script location. Most paths should work automatically if you follow the folder structure correctly.

## How Paths Work in the Scripts

```
Your System Path:
C:\Users\YourUsername\Documents\Competetive_scrapper\codes\competitor-scraper\
├── windows\
│   ├── setup_database.bat      ← Scripts are here
│   └── start_all.bat
├── database\
├── .venv\                        ← Virtual environment (goes up 1 level from project root)
└── ...
```

The batch files calculate paths like this:
- `SCRIPT_DIR` = where the `.bat` file is located (windows folder)
- `PROJECT_ROOT` = one level up from the script (the main competitor-scraper folder)
- `VENV_PATH` = the virtual environment (up from PROJECT_ROOT)

## If You Need to Change Paths

### Option 1: Using Different Virtual Environment Location

If your `.venv` folder is in a different location, edit the `.bat` file and find this line:

```batch
set VENV_PATH=%PROJECT_ROOT%\..\\.venv
```

Replace it with your actual path. Examples:

```batch
REM If .venv is in the project root:
set VENV_PATH=%PROJECT_ROOT%\.venv

REM If .venv is elsewhere, use absolute path:
set VENV_PATH=C:\Users\YourUsername\path\to\.venv
```

### Option 2: Using Different Project Location

If the entire project is in a different location, update:

```batch
set PROJECT_ROOT=%SCRIPT_DIR%..
```

To:

```batch
set PROJECT_ROOT=C:\Users\YourUsername\path\to\competitor-scraper
```

### Option 3: Using a Python Installation Not in PATH

If Python isn't available in your system PATH, specify the full path:

```batch
set PYTHON_EXE=C:\Program Files\Python311\python.exe
set PIP_EXE=C:\Program Files\Python311\Scripts\pip.exe
```

## Quick Verification

Before running the batch files:

1. **Check Python is installed:**
   ```powershell
   python --version
   ```

2. **Check virtual environment exists:**
   ```powershell
   ls .venv\Scripts\python.exe
   ```
   (Run this from your project root)

3. **Verify project structure:**
   - Ensure you have these folders: `database/`, `api/`, `gemini_extractor/`, `scrapers/`

## Common Issues

| Issue | Solution |
|-------|----------|
| "Python not found" | Install Python or add it to PATH |
| "Virtual environment not found" | Run `python -m venv .venv` in project root |
| "Module not found" | Run `pip install -r requirements.txt` |
| "Database error" | Check `database/` folder exists |

## Step-by-Step Setup

1. Clone/extract the project to your desired location
2. Open PowerShell in the project root
3. Create virtual environment: `python -m venv .venv`
4. Navigate to `windows/` folder
5. Run `start_all.bat` or `setup_database.bat`

That's it! The relative paths should handle the rest automatically.
