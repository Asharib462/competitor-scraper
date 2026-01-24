#!/usr/bin/env python3
"""
Competitor Product Import Script

Imports competitor products (Sporlan, Parker, Sanhua, etc.) from Excel files.
Uses field_mappings.py to handle different column naming conventions.
"""

import pandas as pd
import sqlite3
import sys
from pathlib import Path
from field_mappings import get_field_value, extract_connection_info, parse_value_with_unit

def clean_text(value):
    """Clean text value"""
    if pd.isna(value):
        return None
    return str(value).strip()

def extract_float(value):
    """
    Extract float from value, handling ranges and complex formats

    Examples:
        "60-50" -> 60.0 (takes first value from range)
        "50/60" -> 50.0 (takes first value)
        "120V" -> 120.0 (strips units)
        "11.0 W" -> 11.0 (strips units)
    """
    if pd.isna(value):
        return None

    # Convert to string
    value_str = str(value).strip()

    # Handle empty strings
    if not value_str:
        return None

    # Try direct float conversion first
    try:
        return float(value_str)
    except:
        pass

    # Handle ranges (e.g., "60-50", "50/60", "110-120")
    # Take the first number
    import re

    # Pattern to find numbers (including decimals)
    number_pattern = r'(\d+\.?\d*)'
    matches = re.findall(number_pattern, value_str)

    if matches:
        try:
            return float(matches[0])
        except:
            pass

    return None

def convert_temp_to_celsius(value):
    """Convert temperature to Celsius (handles F or C input)"""
    if not value:
        return None

    val_float = extract_float(value)
    if val_float is None:
        return None

    # Simple heuristic: temps > 100 are likely Fahrenheit
    if val_float > 100:
        return (val_float - 32) * 5/9
    else:
        return val_float

def normalize_valve_operation(value):
    """Normalize valve operation"""
    if not value:
        return None

    val_str = str(value).strip()

    if val_str in ['Normally Closed', 'N.C.', 'NC']:
        return 'NC'
    elif val_str in ['Normally Open', 'N.O.', 'NO']:
        return 'NO'

    return val_str

def determine_product_type(row):
    """Determine if product is valve or coil"""
    # Check product_name or product_type fields
    for field in ['product_name', 'product_type', 'Product name', 'type']:
        val = row.get(field)
        if pd.notna(val):
            name = str(val).lower()
            if 'coil' in name:
                return 'coil'
            elif 'valve' in name:
                return 'valve'
    return 'valve'  # Default to valve

def calculate_completeness(product):
    """Calculate data completeness score (0-100)"""
    critical_fields = [
        'model_number', 'inlet_connection_type', 'inlet_size_in',
        'max_working_pressure_psi'
    ]

    filled = sum(1 for field in critical_fields if product.get(field) is not None)
    return (filled / len(critical_fields)) * 100

def import_competitor_products(db_path, manufacturer, excel_path):
    """
    Import competitor products (works for Sporlan, Parker, Sanhua, etc.)

    Args:
        db_path: Path to database
        manufacturer: 'sporlan', 'parker', 'sanhua', 'copeland'
        excel_path: Path to Excel file
    """

    print(f"\n{'='*70}")
    print(f"IMPORTING {manufacturer.upper()} PRODUCTS")
    print(f"{'='*70}")
    print(f"Database: {db_path}")
    print(f"Excel file: {excel_path}")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get manufacturer ID
    cursor.execute("SELECT id FROM manufacturers WHERE name = ?", (manufacturer,))
    result = cursor.fetchone()
    if not result:
        print(f"[ERROR] Manufacturer '{manufacturer}' not found in database")
        print(f"Available: danfoss, parker, sporlan, sanhua, copeland")
        return 0, 0

    mfr_id = result[0]

    # Read Excel
    df = pd.read_excel(excel_path)
    print(f"Loaded {len(df)} rows from Excel")
    print(f"Columns in file: {len(df.columns)}")

    imported = 0
    skipped = 0

    for idx, row in df.iterrows():
        try:
            # Use field mapping to get values
            model = get_field_value(row, manufacturer, 'model_number')
            if not model:
                skipped += 1
                continue

            # Extract connection info (intelligent parsing)
            conn_info = extract_connection_info(row, manufacturer)

            # Get pressure (handles different units and column names)
            max_pressure_psi = get_field_value(row, manufacturer, 'max_working_pressure_psi')
            if max_pressure_psi and isinstance(max_pressure_psi, str):
                max_pressure_psi, _ = parse_value_with_unit(max_pressure_psi, 'pressure')
            else:
                max_pressure_psi = extract_float(max_pressure_psi)

            # Get port/orifice size
            port_size = get_field_value(row, manufacturer, 'port_size_in')
            orifice_size = get_field_value(row, manufacturer, 'orifice_size')

            # Parse if string
            if isinstance(port_size, str):
                port_size, _ = parse_value_with_unit(port_size, 'size')
            else:
                port_size = extract_float(port_size)

            if isinstance(orifice_size, str):
                orifice_size, unit = parse_value_with_unit(orifice_size, 'size')
                # Convert to mm if in inches
                if orifice_size and unit == 'inches':
                    orifice_size = orifice_size * 25.4
            else:
                orifice_size = extract_float(orifice_size)

            product = {
                'manufacturer_id': mfr_id,
                'model_number': clean_text(model),
                'product_name': clean_text(get_field_value(row, manufacturer, 'product_name')),
                'series': clean_text(get_field_value(row, manufacturer, 'series')),
                'product_type': determine_product_type(row),

                # Connections (from intelligent parsing)
                'inlet_connection_type': conn_info.get('inlet_type'),
                'inlet_size_in': conn_info.get('inlet_size_in'),
                'outlet_connection_type': conn_info.get('outlet_type'),
                'outlet_size_in': conn_info.get('outlet_size_in'),

                # Legacy fields
                'connection_type': conn_info.get('inlet_type'),
                'connection_size_in': conn_info.get('inlet_size_in'),
                'port_size_in': port_size,
                'orifice_size_mm': orifice_size,

                # Electrical
                'voltage_ac': extract_float(get_field_value(row, manufacturer, 'voltage_ac')),
                'voltage_dc': extract_float(get_field_value(row, manufacturer, 'voltage_dc')),
                'frequency_hz': extract_float(get_field_value(row, manufacturer, 'frequency_hz')),
                'power_watts': extract_float(get_field_value(row, manufacturer, 'power_watts')),

                # Store exact text values (preserves ranges like "60-50")
                'frequency_range': clean_text(get_field_value(row, manufacturer, 'frequency_hz')),
                'voltage_range': clean_text(get_field_value(row, manufacturer, 'voltage_ac')),

                # Additional fields
                'enclosure': clean_text(row.get('enclosure')),
                'coil_compatibility': clean_text(row.get('coil_compatibility')),
                'notes': clean_text(row.get('description')) or clean_text(row.get('notes')),

                # Pressure (normalized to PSI)
                'max_working_pressure_psi': max_pressure_psi,
                'max_diff_pressure_psi': extract_float(get_field_value(row, manufacturer, 'max_diff_pressure_psi')),
                'min_diff_pressure_psi': extract_float(get_field_value(row, manufacturer, 'min_diff_pressure_psi')),

                # Temperature (convert to Celsius if needed)
                'medium_temp_min_c': convert_temp_to_celsius(
                    get_field_value(row, manufacturer, 'medium_temp_min_c') or
                    get_field_value(row, manufacturer, 'medium_temp_min_f')
                ),
                'medium_temp_max_c': convert_temp_to_celsius(
                    get_field_value(row, manufacturer, 'medium_temp_max_c') or
                    get_field_value(row, manufacturer, 'medium_temp_max_f')
                ),

                # Flow
                'cv_value': extract_float(get_field_value(row, manufacturer, 'cv_value')),
                'kv_value': extract_float(get_field_value(row, manufacturer, 'kv_value')),

                # Materials
                'body_material': clean_text(get_field_value(row, manufacturer, 'body_material')),
                'seal_material': clean_text(get_field_value(row, manufacturer, 'seal_material')),

                # Application
                'valve_operation': normalize_valve_operation(get_field_value(row, manufacturer, 'valve_operation')),
            }

            product['data_completeness'] = calculate_completeness(product)

            # Insert product
            cursor.execute("""
                INSERT OR REPLACE INTO products (
                    manufacturer_id, model_number, product_name, series, product_type,
                    inlet_connection_type, inlet_size_in, outlet_connection_type, outlet_size_in,
                    connection_type, connection_size_in, port_size_in, orifice_size_mm,
                    voltage_ac, voltage_dc, frequency_hz, power_watts,
                    frequency_range, voltage_range, enclosure, coil_compatibility, notes,
                    max_working_pressure_psi, max_diff_pressure_psi, min_diff_pressure_psi,
                    medium_temp_min_c, medium_temp_max_c,
                    cv_value, kv_value, body_material, seal_material, valve_operation,
                    data_completeness
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                product['manufacturer_id'], product['model_number'], product['product_name'],
                product['series'], product['product_type'],
                product['inlet_connection_type'], product['inlet_size_in'],
                product['outlet_connection_type'], product['outlet_size_in'],
                product['connection_type'], product['connection_size_in'],
                product['port_size_in'], product['orifice_size_mm'],
                product['voltage_ac'], product['voltage_dc'], product['frequency_hz'], product['power_watts'],
                product['frequency_range'], product['voltage_range'], product['enclosure'],
                product['coil_compatibility'], product['notes'],
                product['max_working_pressure_psi'], product['max_diff_pressure_psi'], product['min_diff_pressure_psi'],
                product['medium_temp_min_c'], product['medium_temp_max_c'],
                product['cv_value'], product['kv_value'],
                product['body_material'], product['seal_material'], product['valve_operation'],
                product['data_completeness']
            ))

            # Get product ID
            cursor.execute("""
                SELECT id FROM products
                WHERE manufacturer_id = ? AND model_number = ?
            """, (product['manufacturer_id'], product['model_number']))
            product_id = cursor.fetchone()[0]

            # Handle refrigerants
            refrigerants = get_field_value(row, manufacturer, 'refrigerants')
            if refrigerants:
                # Delete existing
                cursor.execute("DELETE FROM product_refrigerants WHERE product_id = ?", (product_id,))

                # Parse and insert - handle comma and slash separators, normalize R-404 -> R404
                refs_str = str(refrigerants).replace('/', ',').replace(';', ',')
                for ref_code in refs_str.split(','):
                    ref_code = ref_code.strip()
                    if not ref_code:
                        continue

                    # Normalize refrigerant code: R-404A -> R404A, 404A -> R404A
                    ref_code = ref_code.upper().replace('-', '')
                    if ref_code and ref_code[0].isdigit():
                        ref_code = 'R' + ref_code

                    # Get or create refrigerant
                    cursor.execute("SELECT id FROM refrigerants WHERE code = ?", (ref_code,))
                    result = cursor.fetchone()

                    if result:
                        ref_id = result[0]
                    else:
                        cursor.execute("INSERT INTO refrigerants (code) VALUES (?)", (ref_code,))
                        ref_id = cursor.lastrowid

                    # Link to product
                    cursor.execute("""
                        INSERT INTO product_refrigerants (product_id, refrigerant_id)
                        VALUES (?, ?)
                    """, (product_id, ref_id))

            imported += 1

            if imported % 100 == 0:
                print(f"  Imported {imported} products...")
                conn.commit()

        except Exception as e:
            print(f"  Error importing row {idx}: {e}")
            skipped += 1
            continue

    conn.commit()
    conn.close()

    print(f"\n{'='*70}")
    print(f"IMPORT COMPLETE")
    print(f"{'='*70}")
    print(f"  [OK] Imported: {imported}")
    print(f"  [SKIP] Skipped: {skipped}")
    print(f"{'='*70}\n")

    return imported, skipped


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python import_competitor.py <manufacturer> <excel_file>")
        print("\nManufacturers: sporlan, parker, sanhua, copeland")
        print("\nExample:")
        print("  python import_competitor.py sporlan processed_data/sporlan_extraction_gemini_vision.xlsx")
        print("  python import_competitor.py parker processed_data/parker_products_extraction.xlsx")
        sys.exit(1)

    manufacturer = sys.argv[1].lower()
    excel_path = sys.argv[2]
    db_path = 'database/products.db'

    # Check if files exist
    if not Path(excel_path).exists():
        print(f"[ERROR] Excel file not found: {excel_path}")
        sys.exit(1)

    if not Path(db_path).exists():
        print(f"[ERROR] Database not found: {db_path}")
        print(f"Run 'python database/init_db.py' first to create the database")
        sys.exit(1)

    import_competitor_products(db_path, manufacturer, excel_path)
