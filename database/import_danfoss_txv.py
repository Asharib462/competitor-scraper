#!/usr/bin/env python3
"""
Import Danfoss TXV (Thermostatic Expansion Valve) data into the database.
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
    """Parse size value in inches (e.g., '1/4 in' -> 0.25)"""
    if pd.isna(value) or value is None:
        return None

    value = str(value).strip().lower().replace(' in', '').replace('"', '')

    # Handle fractions
    fraction_map = {
        '1/8': 0.125, '3/16': 0.1875, '1/4': 0.25, '5/16': 0.3125,
        '3/8': 0.375, '7/16': 0.4375, '1/2': 0.5, '5/8': 0.625,
        '3/4': 0.75, '7/8': 0.875, '1': 1.0, '1-1/8': 1.125,
        '1-1/4': 1.25, '1-3/8': 1.375, '1-1/2': 1.5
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
        # Remove units if present
        val_str = str(value).strip()
        # Extract numeric part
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

    # Split by common delimiters
    refs = str(value).replace(';', '/').replace(',', '/').split('/')
    return [r.strip() for r in refs if r.strip()]


def parse_capacity_kw(value):
    """Parse capacity in kW (e.g., '1.46 kW' -> 1.46)"""
    if pd.isna(value) or value is None:
        return None
    val_str = str(value).strip().lower().replace('kw', '').strip()
    try:
        return float(val_str)
    except:
        return None


def parse_capacity_tr(value):
    """Parse capacity in TR (e.g., '0.41 TR' -> 0.41)"""
    if pd.isna(value) or value is None:
        return None
    val_str = str(value).strip().lower().replace('tr', '').strip()
    try:
        return float(val_str)
    except:
        return None


def parse_percent(value):
    """Parse percentage value (e.g., '15 %' -> 15.0)"""
    if pd.isna(value) or value is None:
        return None
    val_str = str(value).strip().replace('%', '').strip()
    try:
        return float(val_str)
    except:
        return None


def parse_temperature_c(value):
    """Parse temperature in Celsius (e.g., '-10 °C' -> -10.0)"""
    if pd.isna(value) or value is None:
        return None
    val_str = str(value).strip().lower().replace('°c', '').replace('c', '').strip()
    try:
        return float(val_str)
    except:
        return None


def get_column_value(row, *possible_names):
    """Try multiple possible column names, return first non-null value"""
    for name in possible_names:
        if name in row.index:
            val = row.get(name)
            if pd.notna(val):
                return val
    return None


def import_danfoss_txv(excel_path: str, db_path: str = 'database/products.db'):
    """Import Danfoss TXV data from Excel file"""
    print(f"\n{'='*70}")
    print(f"IMPORTING DANFOSS TXV DATA")
    print(f"{'='*70}")
    print(f"Source: {excel_path}")
    print(f"Database: {db_path}")

    # Read Excel file - skip the priority row if present
    df = pd.read_excel(excel_path)

    # Check if first row looks like priority values (contains numbers like 0, 1, 2...)
    first_row = df.iloc[0] if len(df) > 0 else None
    if first_row is not None:
        # Check if first few values look like priority numbers
        first_vals = [str(v).strip() for v in first_row.head(10).values if pd.notna(v)]
        if any(v.isdigit() and int(v) < 20 for v in first_vals[:5]):
            print("Detected priority row, skipping it...")
            df = df.iloc[1:].reset_index(drop=True)

    print(f"Found {len(df)} rows in Excel file")

    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get Danfoss manufacturer ID
    cursor.execute("SELECT id FROM manufacturers WHERE name = 'danfoss'")
    result = cursor.fetchone()
    if not result:
        print("ERROR: Danfoss manufacturer not found in database")
        return 0
    danfoss_id = result[0]
    print(f"Danfoss manufacturer ID: {danfoss_id}")

    # Track statistics
    imported = 0
    skipped = 0
    errors = 0

    for idx, row in df.iterrows():
        try:
            # model_number = <ID> (PIM ID e.g., 068U3996)
            model_number = clean_text(row.get('<ID>'))

            # Series from Parts Program name (e.g., T2/TE2) or fallback to Product Type (e.g., TUB)
            series = clean_text(get_column_value(row, 'Parts Program name', 'Product Type'))
            product_name = clean_text(row.get('Product name'))

            if not model_number:
                skipped += 1
                continue

            # Skip priority/header rows (check if ID looks like a priority number)
            if model_number.lower() == 'priority' or (model_number.isdigit() and int(model_number) < 20):
                skipped += 1
                continue

            # Check if product already exists
            cursor.execute(
                "SELECT id FROM products WHERE model_number = ? AND manufacturer_id = ? AND product_type = ?",
                (model_number, danfoss_id, 'expansion_valve')
            )
            if cursor.fetchone():
                skipped += 1
                continue

            # Parse values - basic specs (try multiple column names for compatibility)
            inlet_size = parse_size_inches(get_column_value(row, 'Inlet size [in]', 'Inlet 1 connection size [in]'))
            outlet_size = parse_size_inches(get_column_value(row, 'Outlet size [in]', 'Outlet 1 connection size [in]'))
            inlet_conn_type = clean_text(get_column_value(row, 'Inlet connection type'))
            outlet_conn_type = clean_text(get_column_value(row, 'Outlet connection type'))
            max_pressure = parse_float(get_column_value(row, 'Max. Working Pressure [psig]'))
            temp_min = parse_float(get_column_value(row, 'Temperature range [°C] [min]'))
            temp_max = parse_float(get_column_value(row, 'Temperature range [°C] [max]'))
            orifice = parse_float(get_column_value(row, 'Orifice size'))
            body_material = clean_text(get_column_value(row, 'Body material'))

            # Parse new TXV-specific values (from Danfoss priority specs)
            capacity_kw = parse_capacity_kw(get_column_value(row, 'Orifice capacities [kW]'))
            capacity_tr = parse_capacity_tr(get_column_value(row, 'Orifice capacities [TR]'))
            bleed_percent = parse_percent(get_column_value(row, 'Bleed [%]'))
            equalization_size = parse_size_inches(get_column_value(row, 'Equalization size [in]'))
            equalization_conn_type = clean_text(get_column_value(row, 'Equalization connection type'))
            equalizer_tube_length = parse_size_inches(get_column_value(row, 'Equal. Capillar tube lgt. [in]', 'Equal. connector length [in]'))
            direction = clean_text(get_column_value(row, 'Direction'))
            check_valve = clean_text(get_column_value(row, 'Check valve'))
            capillary_tube_length = parse_size_inches(get_column_value(row, 'Capillary tube length [in]', 'Cap. tube length fraction [in]'))
            mop_point = parse_temperature_c(get_column_value(row, 'MOP Point [°C]'))

            # Insert product with all TXV fields
            # model_number = <ID> (PIM ID e.g., 068U3996)
            cursor.execute("""
                INSERT INTO products (
                    manufacturer_id, model_number, product_name, series,
                    product_type, inlet_connection_type, inlet_size_in,
                    outlet_connection_type, outlet_size_in, max_working_pressure_psi,
                    medium_temp_min_c, medium_temp_max_c, orifice_size_mm, body_material,
                    capacity_kw, capacity_tr, bleed_percent, equalization_size_in,
                    equalization_connection_type, equalizer_tube_length_in, direction,
                    check_valve, capillary_tube_length_in, mop_point_c
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                danfoss_id, model_number, product_name, series,
                'expansion_valve', inlet_conn_type, inlet_size,
                outlet_conn_type, outlet_size, max_pressure,
                temp_min, temp_max, orifice, body_material,
                capacity_kw, capacity_tr, bleed_percent, equalization_size,
                equalization_conn_type, equalizer_tube_length, direction,
                check_valve, capillary_tube_length, mop_point
            ))

            product_id = cursor.lastrowid

            # Parse and insert refrigerants (try multiple columns)
            refrigerants = parse_refrigerants(get_column_value(row, 'Refrigerants', 'UL approved refrigerants'))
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

            if imported % 500 == 0:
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
        print("Usage: python import_danfoss_txv.py <excel_file> [database_path]")
        sys.exit(1)

    excel_path = sys.argv[1]
    db_path = sys.argv[2] if len(sys.argv) > 2 else 'database/products.db'

    if not Path(excel_path).exists():
        print(f"ERROR: File not found: {excel_path}")
        sys.exit(1)

    import_danfoss_txv(excel_path, db_path)
