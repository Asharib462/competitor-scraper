#!/usr/bin/env python3
"""
Simple API startup script for Windows compatibility
"""
import sys
import os

# Add current directory to path
sys.path.insert(0, os.getcwd())

# Load Gemini API key from config
try:
    from gemini_config import GEMINI_API_KEY
    if GEMINI_API_KEY and GEMINI_API_KEY != "YOUR_API_KEY_HERE":
        os.environ["GEMINI_API_KEY"] = GEMINI_API_KEY
except ImportError:
    pass

from api.main import app
from uvicorn import run

if __name__ == "__main__":
    print("Starting Product Matching API...")
    print("API will be available at: http://localhost:8003")
    print("Interactive docs: http://localhost:8003/docs")
    
    # Check if Gemini API is configured
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key and gemini_key != "YOUR_API_KEY_HERE":
        print("✓ Gemini API Key configured - Image upload enabled")
    else:
        print("⚠ Gemini API Key not configured")
        print("  To enable image upload:")
        print("  1. Edit gemini_config.py")
        print("  2. Replace GEMINI_API_KEY = 'YOUR_API_KEY_HERE'")
        print("  3. With your actual API key from https://ai.google.dev/")
    
    print("\nPress Ctrl+C to stop\n")
    
    run(app, host="127.0.0.1", port=8003, reload=False)
