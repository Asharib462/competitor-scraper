#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dynamic Competitor Product Importer

Automatically scans processed_data folder and imports all Excel and JSON files.
Detects manufacturer from filename patterns.
"""

import sys
import subprocess
from pathlib import Path
import os

# Set UTF-8 encoding for Windows compatibility
os.environ['PYTHONIOENCODING'] = 'utf-8'

def get_manufacturer_from_filename(filename):
    """Extract manufacturer name from filename"""
    filename_lower = filename.lower()
    
    # Check for known manufacturers in filename
    if 'sporlan' in filename_lower:
        return 'sporlan'
    elif 'parker' in filename_lower:
        return 'parker'
    elif 'sanhua' in filename_lower:
        return 'sanhua'
    elif 'copeland' in filename_lower:
        return 'copeland'
    else:
        # Try to extract from first word
        first_word = filename.split('_')[0].lower()
        if first_word in ['sporlan', 'parker', 'sanhua', 'copeland']:
            return first_word
    
    return None

def import_all_competitor_products(db_path='database/products.db'):
    """Scan processed_data folder and import all Excel and JSON files"""
    
    processed_data_dir = Path('processed_data')
    
    if not processed_data_dir.exists():
        print(f"[ERROR] processed_data folder not found")
        return 0, 0
    
    # Find all Excel and JSON files
    excel_files = list(processed_data_dir.glob('*.xlsx'))
    json_files = list(processed_data_dir.glob('*.json'))
    
    all_files = excel_files + json_files
    
    if not all_files:
        print(f"[WARNING] No Excel or JSON files found in processed_data/")
        return 0, 0
    
    print(f"Found {len(excel_files)} Excel files and {len(json_files)} JSON files in processed_data/")
    print()
    
    total_imported = 0
    total_skipped = 0
    
    # Import Excel files first
    for excel_file in sorted(excel_files):
        # Skip temp files
        if excel_file.name.startswith('~'):
            continue
        
        manufacturer = get_manufacturer_from_filename(excel_file.name)
        
        if not manufacturer:
            print(f"[SKIP] Skipping {excel_file.name} - manufacturer not detected")
            continue
        
        print(f"[*] Importing {excel_file.name} as {manufacturer.upper()}...")
        
        # Get absolute path for the excel file
        excel_abs_path = excel_file.absolute()
        
        # Call import_competitor.py with absolute paths
        result = subprocess.run(
            [sys.executable, str(Path('database/import_competitor.py').absolute()), manufacturer, str(excel_abs_path)],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace'
        )
        
        if result.returncode == 0:
            print(f"   [OK] {manufacturer.upper()} imported successfully")
        else:
            print(f"   [ERROR] Failed to import {manufacturer.upper()}")
            if result.stderr:
                error_msg = result.stderr[:200] if result.stderr else "Unknown error"
                print(f"      {error_msg}")
        
        print()
    
    # Import JSON files
    for json_file in sorted(json_files):
        manufacturer = get_manufacturer_from_filename(json_file.name)
        
        print(f"[*] Importing JSON file {json_file.name}...")
        
        # Get absolute path for the json file
        json_abs_path = json_file.absolute()
        
        # Call import_json_products.py with absolute paths
        import_script = Path('database/import_json_products.py').absolute()
        cmd = [sys.executable, str(import_script), str(json_abs_path)]
        
        if manufacturer:
            cmd.append(manufacturer)
            print(f"   Using manufacturer: {manufacturer.upper()}")
        else:
            print(f"   Auto-detecting manufacturer from URL...")
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace'
        )
        
        if result.returncode == 0:
            print(f"   [OK] JSON file imported successfully")
            # Print output to see stats
            if result.stdout:
                for line in result.stdout.split('\n'):
                    if 'Imported:' in line or 'Skipped:' in line:
                        print(f"   {line.strip()}")
        else:
            print(f"   [ERROR] Failed to import JSON file")
            if result.stderr:
                error_msg = result.stderr[:200] if result.stderr else "Unknown error"
                print(f"      {error_msg}")
        
        print()
    
    return total_imported, total_skipped

if __name__ == '__main__':
    # Always use relative path from PROJECT_ROOT
    db_path = 'database/products.db'
    
    if not Path(db_path).exists():
        print(f"[ERROR] Database not found: {db_path}")
        print(f"Current directory: {Path.cwd()}")
        print(f"Expected path: {Path(db_path).absolute()}")
        sys.exit(1)
    
    print(f"Using database: {Path(db_path).absolute()}")
    import_all_competitor_products(db_path)
