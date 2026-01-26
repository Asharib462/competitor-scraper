#!/usr/bin/env python3
"""
Database Setup Script - Quick Start
====================================

Sets up the complete product matching database from Excel files.
Perfect for someone who just cloned the repository.

Usage:
    python3 setup_database.py

What it does:
1. Initializes database with schema
2. Imports Danfoss products (valves + coils)
3. Imports Sporlan products from processed_data
4. Imports Parker products from processed_data
5. Computes product matches

Requirements:
- Excel files must exist in processed_data/ folder
- Danfoss files must exist in danfoss_data/ folder

Output:
    database/products.db with ~855 products and 538+ matches
"""

import sys
import subprocess
import os
from pathlib import Path
import sqlite3

# Get the directory where this script is located (project root)
SCRIPT_DIR = Path(__file__).parent.resolve()

# Change to project root directory to ensure relative paths work
os.chdir(SCRIPT_DIR)

# Use the current Python interpreter (works on both Windows and Unix)
PYTHON = sys.executable

def print_header(text):
    """Print formatted header"""
    print(f"\n{'='*70}")
    print(f"  {text}")
    print(f"{'='*70}\n")

def print_step(step_num, total_steps, description):
    """Print step header"""
    print(f"\n[STEP {step_num}/{total_steps}] {description}")
    print("-" * 70)

def run_command(cmd_args, description):
    """Run command and handle errors

    Args:
        cmd_args: List of command arguments (e.g., ['database/init_db.py', 'database/products.db'])
        description: Human-readable description of the command
    """
    print(f"[...] {description}...")
    try:
        # Build full command with Python interpreter
        full_cmd = [PYTHON] + cmd_args
        result = subprocess.run(
            full_cmd,
            capture_output=True,
            text=True,
            check=True,
            cwd=SCRIPT_DIR  # Ensure we run from project root
        )
        if result.stdout:
            print(result.stdout)
        print(f"[OK] {description} - SUCCESS")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[FAILED] {description} - FAILED")
        if e.stderr:
            print(f"Error: {e.stderr}")
        if e.stdout:
            print(f"Output: {e.stdout}")
        return False

def check_file_exists(file_path, description):
    """Check if file exists and print status"""
    path = Path(file_path)
    exists = path.exists()
    status = "[OK]" if exists else "[MISSING]"
    print(f"  {status} {description}: {file_path}")
    return exists

def main():
    """Main setup function"""
    print_header("PRODUCT MATCHING DATABASE SETUP")
    print("This script sets up the database from Excel files")
    print("Estimated time: 1-2 minutes")
    print(f"Working directory: {SCRIPT_DIR}\n")

    # Check working directory
    if not Path("database").exists():
        print("[ERROR] Must run from project root directory")
        print(f"Current directory: {Path.cwd()}")
        print("\nPlease run: cd /path/to/competitor-scraper")
        return 1

    # Check required files
    print_step(0, 9, "Checking Required Files")

    required_files = {
        "database/init_db.py": "Database initialization script",
        "database/import_danfoss.py": "Danfoss import script",
        "database/import_competitor.py": "Competitor import script",
        "database/compute_matches.py": "Match computation script",
        "danfoss_data/Solenoid_Valves extract_06102025.xlsx": "Danfoss valves data",
        "processed_data/sporlan_extraction_gemini_pro_vision_ocr_context.xlsx": "Sporlan products",
    }

    missing_files = []
    for file_path, description in required_files.items():
        if not check_file_exists(file_path, description):
            missing_files.append(file_path)

    # Check optional files
    optional_files = {
        "processed_data/parker_products_extraction.xlsx": "Parker products",
        "danfoss_data/Updated_Solenoid_coils extract_06102025.xlsx": "Danfoss coils"
    }

    print("\nOptional files:")
    for file_path, description in optional_files.items():
        check_file_exists(file_path, description)

    if missing_files:
        print(f"\n[ERROR] Missing {len(missing_files)} required file(s)!")
        print("\nPossible solutions:")
        print("  1. Ensure you cloned the complete repository with data files")
        print("  2. Run extraction: python3 demo_extraction_pipeline.py")
        print("  3. Check that processed_data/ and danfoss_data/ folders exist")
        return 1

    print(f"\n[OK] All required files present!")

    # Step 1: Initialize database
    print("\n" + "="*70)
    print_step(1, 9, "Initialize Database Schema")
    if not run_command(
        ["database/init_db.py", "database/products.db"],
        "Creating database schema and tables"
    ):
        print("\n[ERROR] Database initialization failed!")
        return 1

    # Step 2: Import Danfoss valves
    print_step(2, 9, "Import Danfoss Products")
    if not run_command(
        ["database/import_danfoss.py", "danfoss_data/Solenoid_Valves extract_06102025.xlsx"],
        "Importing Danfoss valves"
    ):
        print("\n[ERROR] Danfoss import failed!")
        return 1

    # Import Danfoss coils (optional)
    coils_file = Path("danfoss_data/Updated_Solenoid_coils extract_06102025.xlsx")
    if coils_file.exists():
        if not run_command(
            ["database/import_danfoss.py", str(coils_file)],
            "Importing Danfoss coils"
        ):
            print("[WARN] Coils import failed, continuing...")
    else:
        print("[INFO] Danfoss coils file not found, skipping...")

    # Step 3: Import Sporlan
    print_step(3, 9, "Import Sporlan Competitor Products")
    if not run_command(
        ["database/import_competitor.py", "sporlan", "processed_data/sporlan_extraction_gemini_pro_vision_ocr_context.xlsx"],
        "Importing Sporlan products"
    ):
        print("\n[ERROR] Sporlan import failed!")
        return 1

    # Step 4: Import Parker (optional)
    print_step(4, 9, "Import Parker Competitor Products")
    parker_file = Path("processed_data/parker_products_extraction.xlsx")
    if parker_file.exists():
        if not run_command(
            ["database/import_competitor.py", "parker", str(parker_file)],
            "Importing Parker products"
        ):
            print("[WARN] Parker import failed, continuing...")
    else:
        print("[INFO] Parker file not found, skipping...")

    # Step 5: Import Danfoss TXV (expansion valves)
    print_step(5, 9, "Import Danfoss TXV Products")
    danfoss_txv_file = Path("danfoss_data/TXVData without TUA TCA.xlsx")
    if danfoss_txv_file.exists():
        if not run_command(
            ["database/import_danfoss_txv.py", str(danfoss_txv_file)],
            "Importing Danfoss TXV products"
        ):
            print("[WARN] Danfoss TXV import failed, continuing...")
    else:
        print("[INFO] Danfoss TXV file not found, skipping...")

    # Step 6: Import Sporlan TXV (expansion valves)
    print_step(6, 9, "Import Sporlan TXV Products")
    sporlan_txv_file = Path("data/thermostatic_expansion_valve/Sporlan/Scrapped/CompetitorTXV_CLEAN.xlsx")
    if sporlan_txv_file.exists():
        if not run_command(
            ["database/import_sporlan_txv.py", str(sporlan_txv_file)],
            "Importing Sporlan TXV products"
        ):
            print("[WARN] Sporlan TXV import failed, continuing...")
    else:
        print("[INFO] Sporlan TXV file not found, skipping...")

    # Step 7: Import Danfoss Filter Driers
    print_step(7, 9, "Import Danfoss Filter Driers")
    danfoss_fd_file = Path("danfoss_data/FilterDrier_No-outdated-codes.xlsx")
    if danfoss_fd_file.exists():
        if not run_command(
            ["database/import_danfoss_filter_driers.py", str(danfoss_fd_file)],
            "Importing Danfoss filter driers"
        ):
            print("[WARN] Danfoss filter drier import failed, continuing...")
    else:
        print("[INFO] Danfoss filter drier file not found, skipping...")

    # Step 8: Import Sporlan Filter Driers
    print_step(8, 9, "Import Sporlan Filter Driers")
    sporlan_fd_file = Path("data/filter_driers/Sporlan/Scrapped/Filter drier clean.xlsx")
    if sporlan_fd_file.exists():
        if not run_command(
            ["database/import_sporlan_filter_driers.py", str(sporlan_fd_file)],
            "Importing Sporlan filter driers"
        ):
            print("[WARN] Sporlan filter drier import failed, continuing...")
    else:
        print("[INFO] Sporlan filter drier file not found, skipping...")

    # Step 9: Compute matches
    print_step(9, 9, "Compute Product Matches")
    if not run_command(
        ["database/compute_matches.py"],
        "Computing similarity scores and product matches"
    ):
        print("\n[ERROR] Match computation failed!")
        return 1

    # Get database statistics
    print_header("DATABASE SETUP COMPLETE!")

    try:
        conn = sqlite3.connect("database/products.db")
        cursor = conn.cursor()

        # Count products by manufacturer
        cursor.execute("""
            SELECT m.display_name, COUNT(*) as count
            FROM products p
            JOIN manufacturers m ON p.manufacturer_id = m.id
            GROUP BY m.display_name
            ORDER BY m.is_primary DESC, count DESC
        """)

        print("\nDatabase Statistics:")
        print("-" * 70)
        total_products = 0
        for display_name, count in cursor.fetchall():
            print(f"  {display_name:30s} {count:>5} products")
            total_products += count

        print(f"  {'-'*30}  {'-'*5}")
        print(f"  {'TOTAL':30s} {total_products:>5} products")

        # Count matches
        cursor.execute("SELECT COUNT(*) FROM product_matches")
        match_count = cursor.fetchone()[0]
        print(f"\n  Pre-computed matches: {match_count:>5}")

        # Count by match type
        cursor.execute("""
            SELECT match_type, COUNT(*)
            FROM product_matches
            GROUP BY match_type
            ORDER BY COUNT(*) DESC
        """)
        print("\n  Match breakdown:")
        for match_type, count in cursor.fetchall():
            print(f"    - {match_type:20s} {count:>5}")

        conn.close()

    except Exception as e:
        print(f"[WARN] Could not retrieve statistics: {e}")

    # Next steps
    print("\n" + "="*70)
    print("SUCCESS! Your database is ready to use.")
    print("="*70)
    print("\nNEXT STEPS:\n")
    print("1. Start the API backend:")
    print("   python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload")
    print("   -> Available at: http://localhost:8001")
    print("   -> API docs: http://localhost:8001/docs\n")

    print("2. Start the frontend (in new terminal):")
    print("   cd frontend && python3 -m http.server 8000")
    print("   -> Available at: http://localhost:8000\n")

    print("3. Open in browser:")
    print("   http://localhost:8000/spec-search.html\n")

    print("="*70)
    print("\nTIP: Use 'python3 database/db_status.py' to check database status anytime")

    return 0

if __name__ == '__main__':
    sys.exit(main())
