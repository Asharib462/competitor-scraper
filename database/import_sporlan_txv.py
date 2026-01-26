#!/usr/bin/env python3
"""
Import Sporlan TXV (Thermostatic Expansion Valve) data into the database.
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
        match = re.search(r'[-+]?\d*\.?\d+', val_str)
        if match:
            return float(match.group())
        return None
    except:
        return None


def parse_fraction(value):
    """Parse fraction string to decimal (e.g., '1/5' -> 0.2, '1-1/2' -> 1.5)"""
    if pd.isna(value) or value is None:
        return None

    val_str = str(value).strip()

    # Handle ranges like '1/8 thru 1/3' - take the first value
    if 'thru' in val_str.lower():
        val_str = val_str.lower().split('thru')[0].strip()

    # Handle mixed fractions like '1-1/2' or '1 1/2'
    if '-' in val_str and '/' in val_str:
        parts = val_str.split('-')
        if len(parts) == 2:
            try:
                whole = float(parts[0])
                frac_parts = parts[1].split('/')
                if len(frac_parts) == 2:
                    return whole + float(frac_parts[0]) / float(frac_parts[1])
            except:
                pass

    # Handle space-separated mixed fractions like '1 1/2'
    if ' ' in val_str and '/' in val_str:
        parts = val_str.split(' ')
        if len(parts) == 2:
            try:
                whole = float(parts[0])
                frac_parts = parts[1].split('/')
                if len(frac_parts) == 2:
                    return whole + float(frac_parts[0]) / float(frac_parts[1])
            except:
                pass

    # Handle simple fractions like '1/5'
    if '/' in val_str:
        parts = val_str.split('/')
        if len(parts) == 2:
            try:
                return float(parts[0]) / float(parts[1])
            except:
                pass

    # Try direct float conversion
    try:
        return float(val_str)
    except:
        return None


def parse_capacity_kw(value):
    """Parse capacity in kW (e.g., '1.46' or '1.46 kW' -> 1.46)"""
    if pd.isna(value) or value is None:
        return None
    val_str = str(value).strip().lower().replace('kw', '').strip()
    try:
        return float(val_str)
    except:
        return None


def parse_capacity_tons(value):
    """Parse capacity in tons - handles decimals and fractions (e.g., '0.41', '1/5' -> 0.2)"""
    if pd.isna(value) or value is None:
        return None

    val_str = str(value).strip().lower()
    # Remove unit suffixes
    for suffix in ['tons', 'tr', 'ton', 'tons of refrigeration']:
        val_str = val_str.replace(suffix, '').strip()

    # Try fraction parsing first (handles '1/5', '1-1/2', etc.)
    result = parse_fraction(val_str)
    if result is not None:
        return result

    # Fallback to direct float
    try:
        return float(val_str)
    except:
        return None


def parse_equalizer_type(value):
    """Parse equalizer type and return normalized equalization info"""
    if pd.isna(value) or value is None:
        return None
    val = str(value).strip().lower()
    if 'internal' in val:
        return 'Internal'
    elif 'external' in val:
        return 'External'
    return clean_text(value)


def parse_refrigerants(value):
    """Parse refrigerant codes from string"""
    if pd.isna(value) or value is None:
        return []

    # Clean up the string - remove charge codes in parentheses like (J), (V), (S)
    val = str(value)
    val = re.sub(r'\s*\([^)]*\)', '', val)  # Remove parenthetical content

    # Remove all brackets and quotes (handle Python list format and malformed data)
    val = val.replace('[', '').replace(']', '').replace("'", "").replace('"', '')

    # Split by common delimiters
    refs = val.replace(';', ',').replace('/', ',').split(',')
    result = []
    for r in refs:
        r = r.strip()
        if not r or r.startswith('('):
            continue

        # Normalize: remove R- or R prefix first, then add R back
        r_upper = r.upper()
        # Remove any existing R- or R prefix
        if r_upper.startswith('R-'):
            r_upper = r_upper[2:]
        elif r_upper.startswith('R') and len(r_upper) > 1 and r_upper[1].isdigit():
            r_upper = r_upper[1:]

        # Now add R prefix to get consistent format like R22, R134A, R404A
        if r_upper and (r_upper[0].isdigit() or re.match(r'^\d+[A-Z]*$', r_upper)):
            r_upper = 'R' + r_upper

        if r_upper and r_upper not in result:
            result.append(r_upper)
    return result


def expand_row_combinations(row):
    """
    Expand a row with comma-separated values into multiple rows.
    Returns a list of dictionaries, each representing a unique combination.
    """
    # Fields that can have comma-separated values
    expandable_fields = [
        'inlet_size (in)', 'outlet_size (in)', 'connection_size (in)',
        'inlet_connection_type', 'outlet_connection_type', 'connection_type',
        'series', 'refrigerants', 'compatible_refrigerants'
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

    # Map Excel column names to expected column names
    column_mapping = {
        'Valve Code': 'model_number',
        'Model': 'series',
        'Inlet Sizes (in.)': 'inlet_size (in)',
        'Outlet Sizes (in.)': 'outlet_size (in)',
        'Connection Type': 'connection_type',
        'Refrigerant': 'refrigerants',
        'Nominal Capacity (Tons)': 'nominal_capacity (Tons)',
        'Application': 'application',
        'Style': 'style',
        'Orifice/ Tonnage ID': 'orifice_id',
        'Body Type': 'body_material',
        'Pressure Equalization': 'equalizer_type',
        'Max. Working Pressure PS (psi)': 'maximum_rated_pressure (psig)',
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
    has_inlet = df['inlet_size (in)'].notna() if 'inlet_size (in)' in df.columns else pd.Series([False] * len(df))
    has_conn_type = df['connection_type'].notna() if 'connection_type' in df.columns else pd.Series([False] * len(df))
    has_conn_size = df['connection_size (in)'].notna() if 'connection_size (in)' in df.columns else pd.Series([False] * len(df))

    df_filtered = df[has_model & (has_inlet | has_conn_type | has_conn_size)]
    print(f"Rows with usable data: {len(df_filtered)}")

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

                # Parse values - try multiple column names
                inlet_size = parse_size_inches(exp_row.get('inlet_size (in)'))
                if inlet_size is None:
                    inlet_size = parse_size_inches(exp_row.get('connection_size (in)'))

                outlet_size = parse_size_inches(exp_row.get('outlet_size (in)'))

                inlet_conn_type = clean_text(exp_row.get('inlet_connection_type'))
                if not inlet_conn_type:
                    inlet_conn_type = clean_text(exp_row.get('connection_type'))

                outlet_conn_type = clean_text(exp_row.get('outlet_connection_type'))
                if not outlet_conn_type:
                    outlet_conn_type = clean_text(exp_row.get('connection_type'))

                # Pressure - try multiple columns
                max_pressure = parse_float(exp_row.get('maximum_rated_pressure (psig)'))
                if max_pressure is None:
                    # Convert bar to psi if available
                    pressure_bar = parse_float(exp_row.get('maximum_rated_pressure (bar)'))
                    if pressure_bar:
                        max_pressure = pressure_bar * 14.5038

                body_material = clean_text(exp_row.get('body_material'))

                # Parse new TXV-specific values (equivalent to Danfoss priority specs)
                # Try multiple capacity columns with fallbacks for better coverage
                capacity_kw = parse_capacity_kw(exp_row.get('nominal_capacity (kW)'))
                if capacity_kw is None:
                    capacity_kw = parse_capacity_kw(exp_row.get('nominal_capacity_of_refrigeration (kW)'))

                capacity_tr = parse_capacity_tons(exp_row.get('nominal_capacity (Tons)'))
                if capacity_tr is None:
                    capacity_tr = parse_capacity_tons(exp_row.get('nominal_capacity (Tons of Refrigeration)'))
                if capacity_tr is None:
                    capacity_tr = parse_capacity_tons(exp_row.get('nominal_capacity (tons_of_refrigeration)'))
                # Sporlan doesn't have bleed - leave as None
                bleed_percent = None
                # Parse equalizer type (Internal/External)
                equalizer_type = parse_equalizer_type(exp_row.get('equalizer_type'))
                # If external, the equalizer connection info might be specified
                equalization_conn_type = equalizer_type  # Store "Internal" or "External"
                equalization_size = None  # Sporlan doesn't specify size separately
                equalizer_tube_length = None  # Sporlan doesn't have this
                # Sporlan doesn't have direction field
                direction = None
                # Sporlan doesn't have check valve field
                check_valve = None
                # Capillary tube length
                capillary_tube_length = parse_size_inches(exp_row.get('standard_cap_tube_length (in)'))
                # MOP point
                mop_point = parse_float(exp_row.get('mop_point (°C)'))
                if mop_point is None:
                    mop_point = parse_float(exp_row.get('mop_point'))

                # Product name
                product_type_desc = clean_text(exp_row.get('product_type'))
                product_name = f"Sporlan {product_type_desc}" if product_type_desc else "Sporlan TXV"

                # Check if product already exists - use ALL columns for uniqueness
                # A product is only a duplicate if ALL columns are identical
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
                    'expansion_valve',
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

                # Insert product with all TXV fields
                cursor.execute("""
                    INSERT INTO products (
                        manufacturer_id, model_number, product_name, series,
                        product_type, inlet_connection_type, inlet_size_in,
                        outlet_connection_type, outlet_size_in, max_working_pressure_psi,
                        body_material, capacity_kw, capacity_tr, bleed_percent,
                        equalization_size_in, equalization_connection_type,
                        equalizer_tube_length_in, direction, check_valve,
                        capillary_tube_length_in, mop_point_c
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    sporlan_id, model_number, product_name, series,
                    'expansion_valve', inlet_conn_type, inlet_size,
                    outlet_conn_type, outlet_size, max_pressure,
                    body_material, capacity_kw, capacity_tr, bleed_percent,
                    equalization_size, equalization_conn_type,
                    equalizer_tube_length, direction, check_valve,
                    capillary_tube_length, mop_point
                ))

                product_id = cursor.lastrowid

                # Parse and insert refrigerants
                refrigerants = parse_refrigerants(exp_row.get('refrigerants'))
                if not refrigerants:
                    refrigerants = parse_refrigerants(exp_row.get('compatible_refrigerants'))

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
        print("Usage: python import_sporlan_txv.py <excel_file> [database_path]")
        sys.exit(1)

    excel_path = sys.argv[1]
    db_path = sys.argv[2] if len(sys.argv) > 2 else 'database/products.db'

    if not Path(excel_path).exists():
        print(f"ERROR: File not found: {excel_path}")
        sys.exit(1)

    import_sporlan_txv(excel_path, db_path)
