#!/usr/bin/env python3
"""
Database Initialization Script

Creates the product matching database with all tables and indexes.
"""

import sqlite3
import sys
from pathlib import Path
import os

def init_database(db_path='database/products.db'):
    """
    Initialize the database with schema

    Args:
        db_path: Path to database file (will be created if doesn't exist)
    """
    # Ensure database directory exists
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)

    # Check if database already exists
    db_exists = db_file.exists()
    if db_exists:
        os.remove(db_path)

    print("Creating database at: {db_path}")

    try:
        # Connect to database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Read and execute schema
        schema_path = Path(__file__).parent / 'schema.sql'
        with open(schema_path, 'r') as f:
            schema_sql = f.read()

        # Execute schema (split by semicolon to handle multiple statements)
        cursor.executescript(schema_sql)

        conn.commit()

        # Verify tables were created
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table'
            ORDER BY name
        """)
        tables = [row[0] for row in cursor.fetchall()]

        print(f"\n[OK] Database initialized successfully!")
        print(f"\nTables created ({len(tables)}):")
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            print(f"  - {table:30s} ({count} records)")

        # Check manufacturers
        cursor.execute("SELECT name, display_name, is_primary FROM manufacturers ORDER BY is_primary DESC, name")
        manufacturers = cursor.fetchall()
        print(f"\nManufacturers configured:")
        for name, display_name, is_primary in manufacturers:
            primary_marker = " * PRIMARY" if is_primary else ""
            print(f"  - {name:15s} -> {display_name}{primary_marker}")

        # Check refrigerants
        cursor.execute("SELECT COUNT(*) FROM refrigerants")
        ref_count = cursor.fetchone()[0]
        print(f"\nRefrigerants seeded: {ref_count}")

        conn.close()

        print(f"\n[OK] Ready to import data!")
        print(f"\nNext steps:")
        print(f"  1. Import Danfoss data:")
        print(f"     python database/import_danfoss.py")
        print(f"  2. Import competitor data:")
        print(f"     python database/import_competitor.py sporlan processed_data/sporlan_extraction_gemini_vision.xlsx")
        print(f"  3. Compute matches:")
        print(f"     python database/compute_matches.py")

        return True

    except Exception as e:
        print(f"\n[ERROR] Error initializing database: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    # Get database path from command line or use default
    db_path = sys.argv[1] if len(sys.argv) > 1 else 'database/products.db'

    success = init_database(db_path)
    sys.exit(0 if success else 1)
