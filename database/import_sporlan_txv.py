#!/usr/bin/env python3
"""
Import Sporlan TXV (Thermostatic Expansion Valve) data into the database.
"""

import pandas as pd
import sqlite3
import sys
from pathlib import Path


def clean_text(value):
    """Clean and normalize text values"""
    if pd.isna(value) or value is None:
        return None
    return str(value).strip()


def parse_size_inches(value):
    """Parse size value in inches (e.g., '3/8' -> 0.375)"""
    if pd.isna(value) or value is None:
        return None

    value = str(value).strip().lower().replace(' in', '').replace('"', '')

    # Handle fractions
    fraction_map = {
        '1/8': 0.125, '3/16': 0.1875, '1/4': 0.25, '5/16': 0.3125,
        '3/8': 0.375, '7/16': 0.4375, '1/2': 0.5, '5/8': 0.625,
        '3/4': 0.75, '7/8': 0.875, '1': 1.0, '1-1/8': 1.125,
        '1-1/4': 1.25, '1-3/8': 1.375, '1-1/2': 1.5, '1 1/8': 1.125,
        '1 1/4': 1.25, '1 3/8': 1.375, '1 1/2': 1.5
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
        import re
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

    # Clean up the string - remove charge codes in parentheses
    import re
    val = str(value)
    val = re.sub(r'\([^)]*\)', '', val)  # Remove parenthetical content

    # Split by common delimiters
    refs = val.replace(';', ',').replace('/', ',').split(',')
    result = []
    for r in refs:
        r = r.strip()
        if r and not r.startswith('('):
            # Normalize refrigerant code (e.g., "12" -> "R12", "R22" stays "R22")
            if r.isdigit() or (len(r) > 0 and r[0].isdigit()):
                r = 'R' + r.lstrip('R')
            result.append(r.upper())
    return result


def import_sporlan_txv(excel_path: str, db_path: str = 'database/products.db'):
    """Import Sporlan TXV data from Excel file"""
    print(f"\n{'='*70}")
    print(f"IMPORTING SPORLAN TXV DATA")
    print(f"{'='*70}")
    print(f"Source: {excel_path}")
    print(f"Database: {db_path}")

    # Read Excel file
    df = pd.read_excel(excel_path)
    print(f"Found {len(df)} rows in Excel file")

    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get or create Sporlan manufacturer
    cursor.execute("SELECT id FROM manufacturers WHERE name = 'sporlan'")
    result = cursor.fetchone()
    if result:
        sporlan_id = result[0]
    else:
        cursor.execute(
            "INSERT INTO manufacturers (name, display_name, is_primary) VALUES (?, ?, ?)",
            ('sporlan', 'Sporlan Division', 0)
        )
        sporlan_id = cursor.lastrowid
    print(f"Sporlan manufacturer ID: {sporlan_id}")

    # Track statistics
    imported = 0
    skipped = 0
    errors = 0

    # Filter rows with useful data (model_number + some connection info)
    df_filtered = df[
        df['model_number'].notna() &
        (df['inlet_size (in)'].notna() | df['connection_type'].notna() | df['connection_size (in)'].notna())
    ]
    print(f"Rows with usable data: {len(df_filtered)}")

    for idx, row in df_filtered.iterrows():
        try:
            model_number = clean_text(row.get('model_number'))
            series = clean_text(row.get('series'))

            if not model_number:
                skipped += 1
                continue

            # Check if product already exists
            cursor.execute(
                "SELECT id FROM products WHERE model_number = ? AND manufacturer_id = ?",
                (model_number, sporlan_id)
            )
            if cursor.fetchone():
                skipped += 1
                continue

            # Parse values - try multiple column names
            inlet_size = parse_size_inches(row.get('inlet_size (in)'))
            if inlet_size is None:
                inlet_size = parse_size_inches(row.get('connection_size (in)'))

            outlet_size = parse_size_inches(row.get('outlet_size (in)'))

            inlet_conn_type = clean_text(row.get('inlet_connection_type'))
            if not inlet_conn_type:
                inlet_conn_type = clean_text(row.get('connection_type'))

            outlet_conn_type = clean_text(row.get('outlet_connection_type'))
            if not outlet_conn_type:
                outlet_conn_type = clean_text(row.get('connection_type'))

            # Pressure - try multiple columns
            max_pressure = parse_float(row.get('maximum_rated_pressure (psig)'))
            if max_pressure is None:
                # Convert bar to psi if available
                pressure_bar = parse_float(row.get('maximum_rated_pressure (bar)'))
                if pressure_bar:
                    max_pressure = pressure_bar * 14.5038

            body_material = clean_text(row.get('body_material'))

            # Product name
            product_type_desc = clean_text(row.get('product_type'))
            product_name = f"Sporlan {product_type_desc}" if product_type_desc else "Sporlan TXV"

            # Insert product
            cursor.execute("""
                INSERT INTO products (
                    manufacturer_id, model_number, product_name, series,
                    product_type, inlet_connection_type, inlet_size_in,
                    outlet_connection_type, outlet_size_in, max_working_pressure_psi,
                    body_material
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sporlan_id, model_number, product_name, series,
                'expansion_valve', inlet_conn_type, inlet_size,
                outlet_conn_type, outlet_size, max_pressure,
                body_material
            ))

            product_id = cursor.lastrowid

            # Parse and insert refrigerants
            refrigerants = parse_refrigerants(row.get('refrigerants'))
            if not refrigerants:
                refrigerants = parse_refrigerants(row.get('compatible_refrigerants'))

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
        print("Usage: python import_sporlan_txv.py <excel_file> [database_path]")
        sys.exit(1)

    excel_path = sys.argv[1]
    db_path = sys.argv[2] if len(sys.argv) > 2 else 'database/products.db'

    if not Path(excel_path).exists():
        print(f"ERROR: File not found: {excel_path}")
        sys.exit(1)

    import_sporlan_txv(excel_path, db_path)
