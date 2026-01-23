#!/usr/bin/env python3
"""
Import Danfoss Filter Driers data into the database.
"""

import pandas as pd
import sqlite3
import sys
import re
from pathlib import Path


def clean_text(value):
    """Clean and normalize text values"""
    if pd.isna(value) or value is None:
        return None
    return str(value).strip()


def parse_size_inches(value):
    """Parse size value in inches (e.g., '3/8 in' -> 0.375)"""
    if pd.isna(value) or value is None:
        return None

    value = str(value).strip().lower().replace(' in', '').replace('"', '')

    # Handle fractions
    fraction_map = {
        '1/8': 0.125, '3/16': 0.1875, '1/4': 0.25, '5/16': 0.3125,
        '3/8': 0.375, '7/16': 0.4375, '1/2': 0.5, '5/8': 0.625,
        '3/4': 0.75, '7/8': 0.875, '1': 1.0, '1-1/8': 1.125,
        '1-1/4': 1.25, '1-3/8': 1.375, '1-1/2': 1.5, '1 1/8': 1.125,
        '1 1/4': 1.25, '1 3/8': 1.375, '1 1/2': 1.5, '1-5/8': 1.625,
        '1 5/8': 1.625, '2-1/8': 2.125, '2 1/8': 2.125,
        '2-5/8': 2.625, '2 5/8': 2.625, '2-3/8': 2.375, '2 3/8': 2.375,
        '3-1/8': 3.125, '3 1/8': 3.125, '3-5/8': 3.625, '3 5/8': 3.625,
    }

    if value in fraction_map:
        return fraction_map[value]

    try:
        return float(value)
    except:
        return None


def parse_float(value):
    """Parse numeric value"""
    if pd.isna(value) or value is None:
        return None
    try:
        val_str = str(value).strip()
        # Remove units like 'cm²', 'in²', etc.
        val_str = re.sub(r'[a-zA-Z²³°]+$', '', val_str).strip()
        match = re.search(r'[-+]?\d*\.?\d+', val_str)
        if match:
            return float(match.group())
        return None
    except:
        return None


def parse_refrigerants(value):
    """Parse refrigerant codes from string"""
    if pd.isna(value) or value is None:
        return []

    val = str(value)
    # Split by semicolon (Danfoss format)
    refs = val.split(';')
    result = []
    for r in refs:
        r = r.strip()
        # Handle formats like "R22/R407C" - split by /
        if '/' in r:
            for sub in r.split('/'):
                sub = sub.strip()
                if sub:
                    result.append(sub.upper())
        elif r:
            result.append(r.upper())
    return result


def import_danfoss_filter_driers(excel_path: str, db_path: str = 'database/products.db'):
    """Import Danfoss Filter Driers data from Excel file"""
    print(f"\n{'='*70}")
    print(f"IMPORTING DANFOSS FILTER DRIERS DATA")
    print(f"{'='*70}")
    print(f"Source: {excel_path}")
    print(f"Database: {db_path}")

    # Read Excel file
    df = pd.read_excel(excel_path)
    print(f"Found {len(df)} rows in Excel file")

    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get Danfoss manufacturer (should already exist as primary)
    cursor.execute("SELECT id FROM manufacturers WHERE name = 'danfoss'")
    result = cursor.fetchone()
    if result:
        danfoss_id = result[0]
    else:
        cursor.execute(
            "INSERT INTO manufacturers (name, display_name, is_primary) VALUES (?, ?, ?)",
            ('danfoss', 'Danfoss A/S', 1)
        )
        danfoss_id = cursor.lastrowid
    print(f"Danfoss manufacturer ID: {danfoss_id}")

    # Track statistics
    imported = 0
    skipped = 0
    errors = 0

    # Filter rows with useful data (Type designation as model number)
    has_type_designation = df['Type designation'].notna() if 'Type designation' in df.columns else pd.Series([False] * len(df))

    df_filtered = df[has_type_designation]
    print(f"Rows with Type designation: {len(df_filtered)}")

    for idx, row in df_filtered.iterrows():
        try:
            model_number = clean_text(row.get('<ID>'))  # PIM ID e.g., 023U1496
            type_designation = clean_text(row.get('Type designation'))  # e.g., DCL 032, DAS 083VV

            # Skip header/priority row and invalid entries
            if not model_number or model_number.lower() == 'priority':
                skipped += 1
                continue

            # Parse connection sizes
            inlet_size = parse_size_inches(row.get('Inlet 1 connection size [in]'))
            outlet_size = parse_size_inches(row.get('Outlet 1 connection size [in]'))

            # Connection types
            inlet_conn_type = clean_text(row.get('Inlet connection type'))
            outlet_conn_type = clean_text(row.get('Outlet connection type'))
            # Generic connection type (fallback field used in matching)
            conn_type = clean_text(row.get('Connection type')) or inlet_conn_type or outlet_conn_type

            # Pressure
            max_pressure = parse_float(row.get('Max. Working Pressure [psig]'))

            # Body material
            body_material = clean_text(row.get('Body material'))

            # NEW COLUMNS - Filter drier specific fields
            # outlet_size_mm - parse from mm value
            outlet_size_mm = parse_float(row.get('Outlet connection size [mm]'))

            # connection_size - DN size (e.g., 'DN 40', 'DN 50')
            connection_size = clean_text(row.get('Connection size'))

            # connection_solder_size_in - solder connection size in inches
            connection_solder_size_in = parse_size_inches(row.get('Connection Solder size [in]'))

            # connection_weld_size_in - weld connection size in inches
            connection_weld_size_in = parse_size_inches(row.get('Connection Weld size [in]'))

            # filter_application - filter application type
            filter_application = clean_text(row.get('Filter application'))

            # Product name
            product_name = clean_text(row.get('Product name'))
            if not product_name:
                product_name = clean_text(row.get('Product description'))
            if not product_name:
                product_name = f"Danfoss Filter Drier {type_designation or model_number}"

            # Series from Product Type (e.g., DAS, DCL, DML) or Brand as fallback
            series = clean_text(row.get('Product Type'))
            if not series:
                series = clean_text(row.get('Brand'))

            # Check if product already exists by model_number (PIM ID)
            cursor.execute("""
                SELECT id FROM products
                WHERE manufacturer_id = ?
                AND model_number = ?
                AND product_type = ?
            """, (danfoss_id, model_number, 'filter_drier'))
            if cursor.fetchone():
                skipped += 1
                continue

            # Insert product (model_number = <ID>, type_designation = Type designation)
            cursor.execute("""
                INSERT INTO products (
                    manufacturer_id, model_number, type_designation, product_name, series,
                    product_type, inlet_connection_type, inlet_size_in,
                    outlet_connection_type, outlet_size_in, connection_type,
                    max_working_pressure_psi, body_material,
                    outlet_size_mm, connection_size, connection_solder_size_in,
                    connection_weld_size_in, filter_application
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                danfoss_id, model_number, type_designation, product_name, series,
                'filter_drier', inlet_conn_type, inlet_size,
                outlet_conn_type, outlet_size, conn_type,
                max_pressure, body_material,
                outlet_size_mm, connection_size, connection_solder_size_in,
                connection_weld_size_in, filter_application
            ))

            product_id = cursor.lastrowid

            # Parse and insert refrigerants
            refrigerants = parse_refrigerants(row.get('Refrigerants'))
            if not refrigerants:
                refrigerants = parse_refrigerants(row.get('UL approved refrigerants'))

            for ref_code in refrigerants:
                # Get or create refrigerant
                cursor.execute("SELECT id FROM refrigerants WHERE code = ?", (ref_code,))
                ref_result = cursor.fetchone()
                if ref_result:
                    ref_id = ref_result[0]
                else:
                    cursor.execute("INSERT INTO refrigerants (code) VALUES (?)", (ref_code,))
                    ref_id = cursor.lastrowid

                # Link product to refrigerant
                cursor.execute(
                    "INSERT OR IGNORE INTO product_refrigerants (product_id, refrigerant_id) VALUES (?, ?)",
                    (product_id, ref_id)
                )

            imported += 1

            if imported % 100 == 0:
                conn.commit()
                print(f"  Progress: {imported} products imported...")

        except Exception as e:
            errors += 1
            if errors <= 5:
                print(f"  Error on row {idx}: {e}")

    conn.commit()
    conn.close()

    print(f"\n{'='*70}")
    print(f"IMPORT COMPLETE")
    print(f"{'='*70}")
    print(f"  Imported: {imported}")
    print(f"  Skipped (duplicates/empty): {skipped}")
    print(f"  Errors: {errors}")
    print(f"{'='*70}\n")

    return imported


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python import_danfoss_filter_driers.py <excel_file> [database_path]")
        sys.exit(1)

    excel_path = sys.argv[1]
    db_path = sys.argv[2] if len(sys.argv) > 2 else 'database/products.db'

    if not Path(excel_path).exists():
        print(f"ERROR: File not found: {excel_path}")
        sys.exit(1)

    import_danfoss_filter_driers(excel_path, db_path)
