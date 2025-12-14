"""
Path Configuration for Product Matching Platform

This file contains all the important paths used in the project.
Modify these paths to match your system setup.

All paths are calculated relative to the project root for portability.
"""

from pathlib import Path

# ============================================================================
# PROJECT ROOT - MODIFY THIS FOR YOUR SYSTEM
# ============================================================================
# Set this to your project directory path
# Example: r"C:\Users\YourName\Documents\competitor-scraper"
PROJECT_ROOT = Path(r"C:\Users\shuvr\Documents\Competetive_scrapper_windows")

# Alternative: Auto-detect (uncomment if you want automatic detection)
# PROJECT_ROOT = Path(__file__).parent.absolute()

# ============================================================================
# DIRECTORY PATHS
# ============================================================================

# Virtual Environment
VENV_DIR = PROJECT_ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"  # Windows
VENV_PIP = VENV_DIR / "Scripts" / "pip.exe"        # Windows

# Core Directories
DATABASE_DIR = PROJECT_ROOT / "database"
API_DIR = PROJECT_ROOT / "api"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
GEMINI_EXTRACTOR_DIR = PROJECT_ROOT / "gemini_extractor"

# Data Directories
DANFOSS_DATA_DIR = PROJECT_ROOT / "danfoss_data"
PROCESSED_DATA_DIR = PROJECT_ROOT / "processed_data"

# Windows Scripts Directory
WINDOWS_DIR = PROJECT_ROOT / "windows"

# ============================================================================
# DATABASE PATHS
# ============================================================================

DATABASE_PATH = DATABASE_DIR / "products.db"
SCHEMA_PATH = DATABASE_DIR / "schema.sql"

# ============================================================================
# DANFOSS DATA FILES
# ============================================================================

DANFOSS_VALVES_FILE = DANFOSS_DATA_DIR / "Solenoid_Valves extract_06102025.xlsx"
DANFOSS_COILS_FILE = DANFOSS_DATA_DIR / "Updated_Solenoid_coils extract_06102025.xlsx"

# ============================================================================
# COMPETITOR DATA FILES (in processed_data/)
# ============================================================================

PARKER_FILE = PROCESSED_DATA_DIR / "parker_products_extraction.xlsx"
SPORLAN_FILE = PROCESSED_DATA_DIR / "sporlan_extraction_gemini_pro_vision_ocr_context.xlsx"

# ============================================================================
# GEMINI EXTRACTOR SCRIPTS
# ============================================================================

GEMINI_PRO_EXTRACTOR = GEMINI_EXTRACTOR_DIR / "extract_vision_gemini_pro.py"
GEMINI_FLASH_EXTRACTOR = GEMINI_EXTRACTOR_DIR / "extract_vision_gemini.py"
PRODUCT_IDENTIFIER = GEMINI_EXTRACTOR_DIR / "product_identifier.py"

# ============================================================================
# DATABASE SCRIPTS
# ============================================================================

INIT_DB_SCRIPT = DATABASE_DIR / "init_db.py"
IMPORT_DANFOSS_SCRIPT = DATABASE_DIR / "import_danfoss.py"
IMPORT_COMPETITOR_SCRIPT = DATABASE_DIR / "import_competitor.py"
IMPORT_ALL_COMPETITORS_SCRIPT = DATABASE_DIR / "import_all_competitors.py"
COMPUTE_MATCHES_SCRIPT = DATABASE_DIR / "compute_matches.py"

# ============================================================================
# API FILES
# ============================================================================

API_MAIN = API_DIR / "main.py"
RUN_API_SCRIPT = PROJECT_ROOT / "run_api.py"

# ============================================================================
# FRONTEND FILES
# ============================================================================

FRONTEND_INDEX = FRONTEND_DIR / "index.html"
FRONTEND_SPEC_SEARCH = FRONTEND_DIR / "spec-search.html"

# ============================================================================
# CONFIGURATION FILES
# ============================================================================

REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"
GEMINI_CONFIG = PROJECT_ROOT / "gemini_config.py"

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_all_competitor_files():
    """
    Get all Excel files from processed_data directory.
    Returns a list of Path objects.
    """
    if not PROCESSED_DATA_DIR.exists():
        return []
    
    excel_files = list(PROCESSED_DATA_DIR.glob("*.xlsx"))
    # Filter out temp files
    return [f for f in excel_files if not f.name.startswith("~")]


def verify_paths():
    """
    Verify that all critical paths exist.
    Returns a dict with path status.
    """
    status = {
        "PROJECT_ROOT": PROJECT_ROOT.exists(),
        "DATABASE_DIR": DATABASE_DIR.exists(),
        "DANFOSS_DATA_DIR": DANFOSS_DATA_DIR.exists(),
        "PROCESSED_DATA_DIR": PROCESSED_DATA_DIR.exists(),
        "DATABASE_PATH": DATABASE_PATH.exists(),
        "VENV_DIR": VENV_DIR.exists(),
    }
    return status


def print_paths():
    """Print all configured paths for debugging."""
    print("=" * 70)
    print("PATH CONFIGURATION")
    print("=" * 70)
    print(f"\nPROJECT ROOT: {PROJECT_ROOT}")
    print(f"\nDirectories:")
    print(f"  Database:         {DATABASE_DIR}")
    print(f"  Danfoss Data:     {DANFOSS_DATA_DIR}")
    print(f"  Processed Data:   {PROCESSED_DATA_DIR}")
    print(f"  Virtual Env:      {VENV_DIR}")
    print(f"\nKey Files:")
    print(f"  Database:         {DATABASE_PATH}")
    print(f"  Schema:           {SCHEMA_PATH}")
    print(f"  Danfoss Valves:   {DANFOSS_VALVES_FILE}")
    print(f"  Danfoss Coils:    {DANFOSS_COILS_FILE}")
    print(f"\nCompetitor Files:")
    for f in get_all_competitor_files():
        print(f"  {f.name}")
    print("=" * 70)


if __name__ == "__main__":
    # When run directly, print all paths and verify them
    print_paths()
    print("\nPath Verification:")
    status = verify_paths()
    for path_name, exists in status.items():
        symbol = "✓" if exists else "✗"
        print(f"  {symbol} {path_name}")
