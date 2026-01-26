#!/usr/bin/env python3
"""
Import Sporlan Filter Driers data into the database.
"""

import pandas as pd
import sqlite3
import sys
import re
from pathlib import Path
from itertools import product as cartesian_product


def clean_text(value):
    """Clean and normalize text values"""
    if pd.isna(value) or value is None:
        return None
    return str(value).strip()


def split_comma_values(value):
    """Split comma-separated values into a list, return [None] if empty"""
    if pd.isna(value) or value is None:
        return [None]

    val_str = str(value).strip()
    if not val_str:
        return [None]

    # Split by comma and clean each part
    parts = [p.strip() for p in val_str.split(',') if p.strip()]
    return parts if parts else [None]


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
        '1 1/4': 1.25, '1 3/8': 1.375, '1 1/2': 1.5, '1-5/8': 1.625,
        '1 5/8': 1.625, '2-1/8': 2.125, '2 1/8': 2.125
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


def expand_row_combinations(row):
    """
    Expand a row with comma-separated values into multiple rows.
    Returns a list of dictionaries, each representing a unique combination.
    """
    # Fields that can have comma-separated values for filter driers
    expandable_fields = [
        'connection_size (Inches)', 'connection_size (in)', 'connection_size (inches)',
        'connection_type', 'inlet_connection_type', 'outlet_connection_type',
        'series', 'refrigerant_compatibility', 'refrigerant'
    ]

    # Build lists of values for each expandable field
    field_values = {}
    for field in expandable_fields:
        if field in row.index:
            field_values[field] = split_comma_values(row.get(field))
        else:
            field_values[field] = [None]

    # Generate all combinations using cartesian product
    keys = list(field_values.keys())
    value_lists = [field_values[k] for k in keys]

    combinations = list(cartesian_product(*value_lists))

    # Create expanded rows
    expanded_rows = []
    for combo in combinations:
        new_row = row.copy()
        for i, key in enumerate(keys):
            new_row[key] = combo[i]
        expanded_rows.append(new_row)

    return expanded_rows


def import_sporlan_filter_driers(excel_path: str, db_path: str = 'database/products.db'):
    """Import Sporlan Filter Driers data from Excel file"""
    print(f"\n{'='*70}")
    print(f"IMPORTING SPORLAN FILTER DRIERS DATA")
    print(f"{'='*70}")
    print(f"Source: {excel_path}")
    print(f"Database: {db_path}")

    # Read Excel file
    df = pd.read_excel(excel_path)
    print(f"Found {len(df)} rows in Excel file")

    # Map Excel column names to expected column names
    column_mapping = {
        'Code': 'model_number',
        'Type': 'series',
        'Inlet Connection type': 'inlet_connection_type',
        'Outlet Connection type': 'outlet_connection_type',
        'Inlet Conn. Size (in.)': 'inlet_connection_size (in)',
        'Outlet Conn. Size (in.)': 'outlet_connection_size (in)',
        'Length (in.)': 'length_in',
        'Drying Capacity (lbs refrigerant)': 'drying_capacity_lbs',
        'Liquid Capacity (TR)': 'liquid_capacity_tr',
        'Max. Working Pressure PS (psi)': 'maximum_rated_pressure (psig)',
        'Competitor': 'competitor_name',
    }
    df = df.rename(columns=column_mapping)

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
    expanded_count = 0

    # Filter rows with useful data (model_number + some connection info)
    has_model = df['model_number'].notna() if 'model_number' in df.columns else pd.Series([False] * len(df))

    df_filtered = df[has_model]
    print(f"Rows with model_number: {len(df_filtered)}")

    for idx, row in df_filtered.iterrows():
        try:
            # Expand row if it has comma-separated values
            expanded_rows = expand_row_combinations(row)
            expanded_count += len(expanded_rows) - 1  # Track extra rows created

            for exp_row in expanded_rows:
                model_number = clean_text(exp_row.get('model_number'))
                series = clean_text(exp_row.get('series'))

                if not model_number:
                    skipped += 1
                    continue

                # Parse values - try multiple column names for connection size
                conn_size = None
                for col in ['connection_size (Inches)', 'connection_size (in)', 'connection_size (inches)', 'connection_size']:
                    if col in exp_row.index:
                        conn_size = parse_size_inches(exp_row.get(col))
                        if conn_size is not None:
                            break

                # Use connection size as inlet/outlet since filter driers typically have same inlet/outlet
                inlet_size = conn_size
                outlet_size = conn_size

                # Connection type
                # NOTE: Sporlan's inlet_connection_type/outlet_connection_type columns contain
                # gender info (Male/Female), NOT connection type. The actual connection type
                # (ODF Solder, SAE FLARE, etc.) is in the connection_type column.
                conn_type = clean_text(exp_row.get('connection_type'))
                # Use conn_type for both inlet/outlet since filter driers typically have same type
                inlet_conn_type = conn_type
                outlet_conn_type = conn_type

                # Pressure - try multiple columns
                max_pressure = None
                for col in ['maximum_rated_pressure (psig)', 'maximum_rated_pressure (psi)',
                           'max_rated_pressure (psig)', 'max_rated_pressure (psi)',
                           'working_pressure (psi)', 'mrp (psi)', 'mrp (psig)']:
                    if col in exp_row.index:
                        max_pressure = parse_float(exp_row.get(col))
                        if max_pressure is not None:
                            break

                # Convert bar to psi if psi not available
                if max_pressure is None:
                    for col in ['maximum_rated_pressure (bar)', 'max_rated_pressure (bar)', 'mrp (bar)']:
                        if col in exp_row.index:
                            pressure_bar = parse_float(exp_row.get(col))
                            if pressure_bar:
                                max_pressure = pressure_bar * 14.5038
                                break

                body_material = clean_text(exp_row.get('construction_material'))

                # NEW COLUMNS - Filter drier specific fields
                # outlet_size_mm - convert from inches to mm (* 25.4)
                outlet_size_in_val = None
                for col in ['outlet_size (Inches)', 'outlet_size (in)', 'outlet_size (inches)', 'outlet_size']:
                    if col in exp_row.index:
                        outlet_size_in_val = parse_size_inches(exp_row.get(col))
                        if outlet_size_in_val is not None:
                            break
                # If no outlet size, use connection size
                if outlet_size_in_val is None:
                    outlet_size_in_val = conn_size
                outlet_size_mm = outlet_size_in_val * 25.4 if outlet_size_in_val else None

                # connection_size - use the raw value from connection_size column (as text)
                connection_size_text = None
                for col in ['connection_size (Inches)', 'connection_size (in)', 'connection_size (inches)', 'connection_size']:
                    if col in exp_row.index:
                        connection_size_text = clean_text(exp_row.get(col))
                        if connection_size_text is not None:
                            break

                # connection_solder_size_in - connection size when type is solder
                connection_solder_size_in = None
                if conn_type and 'solder' in conn_type.lower():
                    connection_solder_size_in = conn_size

                # connection_weld_size_in - Sporlan doesn't have weld connections, always None
                connection_weld_size_in = None

                # filter_application - from applications column
                filter_application = clean_text(exp_row.get('applications'))

                # Product name
                product_type_desc = clean_text(exp_row.get('product_type'))
                product_name = f"Sporlan {product_type_desc}" if product_type_desc else "Sporlan Filter Drier"

                # Check if product already exists - use ALL columns for uniqueness
                cursor.execute("""
                    SELECT id FROM products
                    WHERE manufacturer_id = ?
                    AND (model_number = ? OR (model_number IS NULL AND ? IS NULL))
                    AND (product_name = ? OR (product_name IS NULL AND ? IS NULL))
                    AND (series = ? OR (series IS NULL AND ? IS NULL))
                    AND product_type = ?
                    AND (inlet_connection_type = ? OR (inlet_connection_type IS NULL AND ? IS NULL))
                    AND (inlet_size_in = ? OR (inlet_size_in IS NULL AND ? IS NULL))
                    AND (outlet_connection_type = ? OR (outlet_connection_type IS NULL AND ? IS NULL))
                    AND (outlet_size_in = ? OR (outlet_size_in IS NULL AND ? IS NULL))
                    AND (max_working_pressure_psi = ? OR (max_working_pressure_psi IS NULL AND ? IS NULL))
                    AND (body_material = ? OR (body_material IS NULL AND ? IS NULL))
                """, (
                    sporlan_id,
                    model_number, model_number,
                    product_name, product_name,
                    series, series,
                    'filter_drier',
                    inlet_conn_type, inlet_conn_type,
                    inlet_size, inlet_size,
                    outlet_conn_type, outlet_conn_type,
                    outlet_size, outlet_size,
                    max_pressure, max_pressure,
                    body_material, body_material
                ))
                if cursor.fetchone():
                    skipped += 1
                    continue

                # Insert product
                cursor.execute("""
                    INSERT INTO products (
                        manufacturer_id, model_number, product_name, series,
                        product_type, inlet_connection_type, inlet_size_in,
                        outlet_connection_type, outlet_size_in, connection_type,
                        max_working_pressure_psi, body_material,
                        outlet_size_mm, connection_size, connection_solder_size_in,
                        connection_weld_size_in, filter_application
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    sporlan_id, model_number, product_name, series,
                    'filter_drier', inlet_conn_type, inlet_size,
                    outlet_conn_type, outlet_size, conn_type,
                    max_pressure, body_material,
                    outlet_size_mm, connection_size_text, connection_solder_size_in,
                    connection_weld_size_in, filter_application
                ))

                product_id = cursor.lastrowid

                # Parse and insert refrigerants
                refrigerants = parse_refrigerants(exp_row.get('refrigerant_compatibility'))
                if not refrigerants:
                    refrigerants = parse_refrigerants(exp_row.get('refrigerant'))
                if not refrigerants:
                    refrigerants = parse_refrigerants(exp_row.get('compatibility'))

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
    print(f"  Expanded rows (from comma-separated): {expanded_count}")
    print(f"  Errors: {errors}")
    print(f"{'='*70}\n")

    return imported


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python import_sporlan_filter_driers.py <excel_file> [database_path]")
        sys.exit(1)

    excel_path = sys.argv[1]
    db_path = sys.argv[2] if len(sys.argv) > 2 else 'database/products.db'

    if not Path(excel_path).exists():
        print(f"ERROR: File not found: {excel_path}")
        sys.exit(1)

    import_sporlan_filter_driers(excel_path, db_path)
