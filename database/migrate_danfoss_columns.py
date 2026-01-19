#!/usr/bin/env python3
"""
Migration script to fix Danfoss column mapping:
- For filter_drier: Move model_number to type_designation
- For expansion_valve (TXV): Clear model_number (was duplicated from product_code)
"""

import sqlite3
import sys
from pathlib import Path


def migrate_danfoss_columns(db_path: str = 'database/products.db'):
    """Migrate Danfoss products to use correct column mapping"""
    print(f"\n{'='*70}")
    print(f"MIGRATING DANFOSS COLUMN MAPPING")
    print(f"{'='*70}")
    print(f"Database: {db_path}")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get Danfoss manufacturer ID
    cursor.execute("SELECT id FROM manufacturers WHERE name = 'danfoss'")
    result = cursor.fetchone()
    if not result:
        print("ERROR: Danfoss manufacturer not found in database")
        conn.close()
        return

    danfoss_id = result[0]
    print(f"Danfoss manufacturer ID: {danfoss_id}")

    # Check if type_designation column exists
    cursor.execute("PRAGMA table_info(products)")
    columns = [col[1] for col in cursor.fetchall()]
    if 'type_designation' not in columns:
        print("Adding type_designation column...")
        cursor.execute("ALTER TABLE products ADD COLUMN type_designation TEXT")
        conn.commit()
        print("  Column added.")

    # Count Danfoss products before migration
    cursor.execute("""
        SELECT product_type, COUNT(*)
        FROM products
        WHERE manufacturer_id = ?
        GROUP BY product_type
    """, (danfoss_id,))
    print("\nDanfoss products by type:")
    for row in cursor.fetchall():
        print(f"  {row[0]}: {row[1]}")

    # Migration 1: Filter Driers - move model_number to type_designation
    print("\n" + "-"*50)
    print("Migration 1: Filter Driers - model_number -> type_designation")
    print("-"*50)

    # Check current state
    cursor.execute("""
        SELECT COUNT(*) FROM products
        WHERE manufacturer_id = ?
        AND product_type = 'filter_drier'
        AND model_number IS NOT NULL
    """, (danfoss_id,))
    filter_driers_with_model = cursor.fetchone()[0]
    print(f"  Filter driers with model_number: {filter_driers_with_model}")

    cursor.execute("""
        SELECT COUNT(*) FROM products
        WHERE manufacturer_id = ?
        AND product_type = 'filter_drier'
        AND type_designation IS NOT NULL
    """, (danfoss_id,))
    filter_driers_with_type = cursor.fetchone()[0]
    print(f"  Filter driers with type_designation: {filter_driers_with_type}")

    # Perform migration for filter driers
    # Note: model_number has NOT NULL constraint, so we set it to product_code
    if filter_driers_with_model > 0 and filter_driers_with_type == 0:
        cursor.execute("""
            UPDATE products
            SET type_designation = model_number,
                model_number = COALESCE(product_code, model_number)
            WHERE manufacturer_id = ?
            AND product_type = 'filter_drier'
            AND model_number IS NOT NULL
        """, (danfoss_id,))
        updated = cursor.rowcount
        print(f"  Migrated {updated} filter driers: model_number -> type_designation")
        print(f"  (model_number set to product_code due to NOT NULL constraint)")
    else:
        print("  Skipping: Already migrated or no data to migrate")

    # Migration 2: TXVs - note on model_number duplication
    print("\n" + "-"*50)
    print("Migration 2: TXVs - check model_number")
    print("-"*50)

    # Check current state
    cursor.execute("""
        SELECT COUNT(*) FROM products
        WHERE manufacturer_id = ?
        AND product_type = 'expansion_valve'
        AND model_number IS NOT NULL
        AND model_number = product_code
    """, (danfoss_id,))
    txvs_with_dup_model = cursor.fetchone()[0]
    print(f"  TXVs with model_number = product_code: {txvs_with_dup_model}")
    print("  (model_number has NOT NULL constraint, keeping as product_code)")

    # Commit changes
    conn.commit()

    # Show sample results
    print("\n" + "-"*50)
    print("Sample migrated data:")
    print("-"*50)

    print("\nFilter Driers (first 5):")
    cursor.execute("""
        SELECT product_code, type_designation, model_number, product_name
        FROM products
        WHERE manufacturer_id = ? AND product_type = 'filter_drier'
        LIMIT 5
    """, (danfoss_id,))
    for row in cursor.fetchall():
        print(f"  code={row[0]}, type_desig={row[1]}, model={row[2]}, name={row[3][:40] if row[3] else None}...")

    print("\nTXVs (first 5):")
    cursor.execute("""
        SELECT product_code, model_number, series, product_name
        FROM products
        WHERE manufacturer_id = ? AND product_type = 'expansion_valve'
        LIMIT 5
    """, (danfoss_id,))
    for row in cursor.fetchall():
        print(f"  code={row[0]}, model={row[1]}, series={row[2]}, name={row[3][:40] if row[3] else None}...")

    conn.close()

    print(f"\n{'='*70}")
    print(f"MIGRATION COMPLETE")
    print(f"{'='*70}\n")


if __name__ == '__main__':
    db_path = sys.argv[1] if len(sys.argv) > 1 else 'database/products.db'

    if not Path(db_path).exists():
        print(f"ERROR: Database not found: {db_path}")
        sys.exit(1)

    migrate_danfoss_columns(db_path)
