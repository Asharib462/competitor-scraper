# Windows Setup Guide

Complete setup guide for the Product Matching Platform on Windows.

## Quick Start (Recommended)

**Simply double-click `start_all.bat` and everything will be set up and launched automatically.**

This single script will:
- ✓ Create Python virtual environment
- ✓ Install all required packages
- ✓ Configure Gemini API (if key is set)
- ✓ Start Backend API (port 8003)
- ✓ Start Frontend (port 9000)
- ✓ Open browser automatically

## Prerequisites

- **Python 3.10+** - Download from https://www.python.org/
  - During installation, check "Add Python to PATH"
- **Gemini API Key** (optional, required for image upload)
  - Get free key from https://ai.google.dev/

## Step-by-Step Setup

### Option 1: Automatic (Recommended)

1. **Double-click** `start_all.bat` in this folder
2. Wait for setup to complete (~30 seconds)
3. Browser opens automatically
4. Done! Start searching for products

### Option 2: Manual Setup

1. **Create Virtual Environment**
   ```
   cd ..
   python -m venv .venv
   .venv\Scripts\activate
   ```

2. **Install Packages**
   ```
   pip install google-generativeai Pillow python-multipart fastapi uvicorn pandas
   ```

3. **Configure Gemini API Key** (optional)
   - Edit `../gemini_config.py`
   - Replace `YOUR_API_KEY_HERE` with your actual key

4. **Start API**
   ```
   python run_api.py
   ```

5. **Start Frontend** (in new command window)
   ```
   cd frontend
   python -m http.server 9000
   ```

6. **Open Browser**
   - http://localhost:9000/spec-search.html

## Enabling Image Upload Feature

Image upload uses Google's Gemini Vision API to identify products from photos.

### Get API Key

1. Go to https://ai.google.dev/
2. Click "Get API Key"
3. Create new project or select existing
4. Generate API key

### Add API Key

1. Edit `../gemini_config.py`
2. Replace this line:
   ```python
   GEMINI_API_KEY = "YOUR_API_KEY_HERE"
   ```
   With:
   ```python
   GEMINI_API_KEY = "AIzaSy..."  # Your actual key
   ```
3. Save file
4. Restart the application (run start_all.bat again)

## Usage

### Search by Model Number

1. Click **Advanced Search** tab
2. Enter model number (e.g., "B9P2")
3. Click **Search**
4. View matching Danfoss products

### Search by Image

1. Click **Image Upload** tab
2. Select product photo
3. Click **Identify Product**
4. System extracts part number via Gemini Vision
5. Automatically shows Danfoss matches

## Troubleshooting

### "Port already in use" Error

```powershell
# Close existing processes:
Get-Process python | Stop-Process -Force
```

Then run start_all.bat again.

### "Module not found" Error

The virtual environment may be corrupted. Delete and recreate:

```powershell
# Go to parent directory
cd ..

# Remove old environment
Remove-Item .venv -Recurse -Force

# Run start_all.bat again - it will recreate automatically
```

### Image Upload Not Working

1. Verify API key is set in `../gemini_config.py`
2. Restart the application
3. Check API logs (should show "✓ Gemini API Key configured")
4. Try uploading a clear product image

### "Connection Refused" on Port 8003 or 9000

Both servers may not have started. Check the command windows:
- Should see "Uvicorn running on" for API
- Should see "Serving HTTP on" for frontend

If not, close both windows and run start_all.bat again.

## File Structure

```
windows/
├── start_all.bat          ← Run this to set everything up
├── README_WINDOWS.md      ← This file
├── setup_notes.txt        ← Additional notes
└── troubleshooting.txt    ← Common issues and fixes
```

## What Gets Installed

| Package | Purpose |
|---------|---------|
| google-generativeai | Gemini Vision API for image recognition |
| Pillow | Image processing and manipulation |
| python-multipart | File upload support |
| fastapi | REST API framework |
| uvicorn | Web server |
| pandas | Data processing |

## Ports Used

- **8003** - Backend API (http://localhost:8003)
- **9000** - Frontend Server (http://localhost:9000)

Make sure these ports are not blocked by firewall.

## Useful URLs

| URL | Purpose |
|-----|---------|
| http://localhost:9000/spec-search.html | Main application |
| http://localhost:8003/docs | API documentation (Swagger) |
| http://localhost:8003/redoc | API documentation (ReDoc) |

## Advanced Options

### Run Without Browser Auto-Open

Edit `start_all.bat`, comment out this line:
```batch
REM start http://localhost:9000/spec-search.html
```

### Run with Different Port

Edit `../api/main.py` and `start_all.bat` to change ports, but generally not needed.

### Development Mode

If making changes to code, restart only the server:

1. Close the API window (Ctrl+C)
2. Run: `python run_api.py`

Frontend auto-reloads on file changes.

## Support

Issues or questions? Check:
- `troubleshooting.txt` in this folder
- Main project README
- API documentation at http://localhost:8003/docs

---

**Created:** December 2025
**Platform:** Windows 10/11
**Python:** 3.10+
