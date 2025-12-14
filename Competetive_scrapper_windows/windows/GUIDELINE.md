# Path Configuration Guide for Batch Files

This guide explains how to update paths in the batch files (`.bat`) to work on your system.

## ⚠️ IMPORTANT: Set Your Project Root Path

**You MUST update the `PROJECT_ROOT` path in the batch files to match your system location.**

Open any `.bat` file (`start_all.bat` or `setup_database.bat`) and find this line:

```batch
set PROJECT_ROOT=%SCRIPT_DIR%\..
```

Replace it with your actual project path. For example:

```batch
REM Replace this with YOUR actual path:
set PROJECT_ROOT=C:\Users\YourUsername\Documents\Danfoss\competitor-scraper\Competetive_scrapper_windows
```

**Example paths:**
- `C:\Users\shuvr\Documents\Danfoss\competitor-scraper\Competetive_scrapper_windows`
- `D:\Projects\competitor-scraper\Competetive_scrapper_windows`
- `C:\workspace\Danfoss\competitor-scraper\Competetive_scrapper_windows`

## Understanding the Path Setup

The batch files use **relative paths** that are automatically calculated based on the script location. However, you need to ensure the `PROJECT_ROOT` points to the correct location on your system.

## How Paths Work in the Scripts

```
Your System Path:
C:\Users\YourUsername\Documents\Danfoss\competitor-scraper\Competetive_scrapper_windows\
├── windows\
│   ├── setup_database.bat      ← Scripts are here
│   └── start_all.bat
├── database\
├── api\
├── frontend\
├── gemini_extractor\
├── .venv\                        ← Virtual environment (created automatically)
└── ...
```

The batch files calculate paths like this:
- `SCRIPT_DIR` = where the `.bat` file is located (windows folder)
- `PROJECT_ROOT` = **YOU MUST SET THIS** to your Competetive_scrapper_windows folder path
- `VENV_PATH` = the virtual environment (inside PROJECT_ROOT)

## If You Need to Change Paths

### ⭐ Step 1: Set Your Project Root (REQUIRED)

**This is the most important step!** Update the PROJECT_ROOT in your batch files:

1. Open `start_all.bat` or `setup_database.bat` in a text editor
2. Find this line:
   ```batch
   set PROJECT_ROOT=%SCRIPT_DIR%\..
   ```
3. Replace with your actual path:
   ```batch
   set PROJECT_ROOT=C:\Users\YourUsername\Documents\Danfoss\competitor-scraper\Competetive_scrapper_windows
   ```

**How to find your path:**
1. Open File Explorer
2. Navigate to the `Competetive_scrapper_windows` folder
3. Click the address bar at the top
4. Copy the full path
5. Paste it into the batch file

### Option 2: Using Different Virtual Environment Location

If your `.venv` folder is in a different location, edit the `.bat` file and find this line:

```batch
set VENV_PATH=%PROJECT_ROOT%\.venv
```

Replace it with your actual path. Examples:

```batch
REM If .venv is elsewhere, use absolute path:
set VENV_PATH=C:\Users\YourUsername\path\to\.venv
```

### Option 3: Double-Check Your Project Location

### Option 3: Double-Check Your Project Location

Make sure your PROJECT_ROOT points to the `Competetive_scrapper_windows` folder:

```batch
REM CORRECT - Points to Competetive_scrapper_windows:
set PROJECT_ROOT=C:\Users\shuvr\Documents\Danfoss\competitor-scraper\Competetive_scrapper_windows

REM WRONG - Points to parent folder:
set PROJECT_ROOT=C:\Users\shuvr\Documents\Danfoss\competitor-scraper
```

The PROJECT_ROOT should contain these folders:
- `api/`
- `database/`
- `frontend/`
- `gemini_extractor/`
- `windows/`

### Option 4: Configure Gemini API Key (Optional - for Image Upload)

To enable image upload and product identification features:

1. Get a free API key from: https://ai.google.dev/
2. Open `gemini_config.py` in the Competetive_scrapper_windows folder
3. Find this line:
   ```python
   GEMINI_API_KEY = "your_gemini_api_key_here"
   ```
4. Replace with your actual API key:
   ```python
   GEMINI_API_KEY = "AIzaSyD..."  # Your actual API key
   ```
5. Save the file

**Note:** This step is optional. The application will work without it, but image upload features will not be available.

### Option 5: Using a Python Installation Not in PATH

If Python isn't available in your system PATH, specify the full path:

```batch
set PYTHON_EXE=C:\Program Files\Python311\python.exe
set PIP_EXE=C:\Program Files\Python311\Scripts\pip.exe
```

## Quick Verification

Before running the batch files:

1. **Check PROJECT_ROOT is set correctly:**
   - Open the batch file and verify the path matches your system
   - Path should point to `Competetive_scrapper_windows` folder

2. **Check Python is installed:**
   ```powershell
   python --version
   ```

3. **(Optional) Configure Gemini API Key:**
   - Edit `gemini_config.py`
   - Add your API key from https://ai.google.dev/
   - Enables image upload feature

4. **Verify project structure:**
   - Ensure you have these folders: `database/`, `api/`, `gemini_extractor/`, `scrapers/`

## Common Issues

| Issue | Solution |
|-------|----------|
| "Python not found" | Install Python or add it to PATH |
| "Virtual environment not found" | Script will create it automatically |
| "Module not found" | Script will install packages automatically |
| "Database error" | Check `database/` folder exists |
| "Image upload not working" | Add Gemini API key to gemini_config.py |

## Step-by-Step Setup

1. **Set your PROJECT_ROOT path** (see Step 1 above) - **REQUIRED**
2. **Configure Gemini API key** in `gemini_config.py` - **Optional for image upload**
3. Open PowerShell in the Competetive_scrapper_windows folder
4. Check Python: `python --version`
5. Navigate to `windows/` folder: `cd windows`
6. Run `start_all.bat` or `setup_database.bat`

## Common Path Errors

| Error Message | Solution |
|---------------|----------|
| "System cannot find the path specified" | Update PROJECT_ROOT to your actual path |
| "Python not found" | Install Python or add it to PATH |
| "Virtual environment not found" | Script will create it automatically |
| "Module not found" | Script will install packages automatically |
| "Database error" | Ensure PROJECT_ROOT points to Competetive_scrapper_windows |
| "Image upload not working" | Configure Gemini API key in gemini_config.py |
| "API key error" | Check gemini_config.py has valid API key |

That's it! The relative paths should handle the rest automatically.
