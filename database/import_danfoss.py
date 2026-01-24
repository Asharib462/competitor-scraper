#!/usr/bin/env python3
"""
Danfoss Product Import Script

Imports Danfoss solenoid valves and coils from Excel files.
"""

import pandas as pd
import sqlite3
import sys
from pathlib import Path
from datetime import datetime

def clean_text(value):
    """Clean text value"""
    if pd.isna(value):
        return None
    return str(value).strip()

def extract_float(value):
    """Extract float from value, handling strings with units like '32.0 bar' or '15.00 mm'"""
    if pd.isna(value):
        return None

    # If already a number, return it
    if isinstance(value, (int, float)):
        return float(value)

    # If string, try to extract number before unit
    if isinstance(value, str):
        # Remove common units and whitespace
        cleaned = value.replace('bar', '').replace('mm', '').replace('in', '').replace('"', '').replace('°C', '').replace('°F', '').replace('Hz', '').replace('W', '').replace('VA', '').replace('V', '').replace('gal/min', '').replace('m³/h', '').strip()
        try:
            return float(cleaned)
        except:
            return None

    return None

def extract_size_inches(inch_value, mm_value):
    """Extract size in inches from either inches or mm field"""
    # Try to extract float first
    inches = extract_float(inch_value)
    if inches:
        return inches

    # Try to parse fractional strings like "7/8 in" or "3/8"
    if inch_value and isinstance(inch_value, str):
        # Remove units and whitespace
        cleaned = str(inch_value).replace('in', '').replace('"', '').strip()

        # Try to parse fraction
        if '/' in cleaned:
            try:
                parts = cleaned.split('/')
                if len(parts) == 2:
                    numerator = float(parts[0].strip())
                    denominator = float(parts[1].strip())
                    return numerator / denominator
            except:
                pass

    # Fall back to mm conversion
    mm = extract_float(mm_value)
    if mm:
        return mm / 25.4

    return None

def normalize_connection_type(value):
    """Normalize connection type"""
    if pd.isna(value):
        return None

    val_str = str(value).upper()

    if 'NPT' in val_str:
        return 'NPT'
    elif 'ODF' in val_str or 'FLARE' in val_str:
        return 'ODF'
    elif 'SAE' in val_str:
        return 'SAE'
    elif 'BSP' in val_str:
        return 'BSP'
    elif 'SOLDER' in val_str or 'SWEAT' in val_str:
        return 'SOLDER'

    return clean_text(value)

def normalize_valve_operation(value):
    """Normalize valve operation"""
    if pd.isna(value):
        return None

    val_str = str(value).strip()

    if val_str in ['Normally Closed', 'N.C.', 'NC']:
        return 'NC'
    elif val_str in ['Normally Open', 'N.O.', 'NO']:
        return 'NO'

    return val_str

def determine_product_type(row):
    """Determine if product is valve or coil"""
    name = str(row.get('Product name', '')).lower()
    if 'coil' in name:
        return 'coil'
    elif 'valve' in name:
        return 'valve'
    return 'unknown'

def extract_orifice_size(row):
    """Extract orifice size in mm"""
    mm = extract_float(row.get('Orifice size [mm]'))
    if mm:
        return mm

    # Check for fractional inches
    frac = row.get('Orifice size fraction [in]')
    if pd.notna(frac):
        inches = parse_fraction(str(frac))
        if inches:
            return inches * 25.4

    return None

def parse_fraction(frac_str):
    """Parse fraction string like '3/8' to decimal"""
    import re
    match = re.match(r'(\d+)/(\d+)', str(frac_str))
    if match:
        return int(match.group(1)) / int(match.group(2))
    return None

def extract_power(row):
    """Extract power consumption in watts"""
    # Try direct watt fields first
    for col in ['Power consumption [W]', 'Power consumption [W] 50Hz', 'Power consumption [W] 60Hz']:
        val = extract_float(row.get(col))
        if val:
            return val

    # Fall back to VA (approximate for resistive loads)
    for col in ['Power consumption 50Hz [VA]', 'Power consumption 60Hz [VA]']:
        val = extract_float(row.get(col))
        if val:
            return val

    return None

def bar_to_psi(bar):
    """Convert bar to PSI"""
    return bar * 14.5038 if bar else None

def extract_from_notes(notes_text):
    """
    Extract structured data from notes field

    Example notes format:
    "Electrical connection: Cable, Supply voltage [V] DC: 24, Enclosure rating IP: IP67"

    Returns dict with extracted values
    """
    import re

    if not notes_text or pd.isna(notes_text):
        return {}

    extracted = {}
    notes_str = str(notes_text)

    # Extract voltage AC (e.g., "Supply voltage [V] AC: 24" or "Supply voltage [V] AC: 208 - 240")
    ac_match = re.search(r'Supply voltage \[V\] AC:\s*([^,]+)', notes_str)
    if ac_match:
        voltage_text = ac_match.group(1).strip()
        extracted['voltage_ac'] = extract_float(voltage_text)
        extracted['voltage_range'] = voltage_text

    # Extract voltage DC (e.g., "Supply voltage [V] DC: 24")
    dc_match = re.search(r'Supply voltage \[V\] DC:\s*([^,]+)', notes_str)
    if dc_match:
        voltage_text = dc_match.group(1).strip()
        extracted['voltage_dc'] = extract_float(voltage_text)
        if 'voltage_range' not in extracted:
            extracted['voltage_range'] = voltage_text

    # Extract frequency (e.g., "Frequency [Hz]: 60 Hz" or "Frequency [Hz]: 50/60 Hz")
    freq_match = re.search(r'Frequency \[Hz\]:\s*([^,]+)', notes_str)
    if freq_match:
        freq_text = freq_match.group(1).strip()
        extracted['frequency_hz'] = extract_float(freq_text)
        extracted['frequency_range'] = freq_text

    # Extract enclosure (e.g., "Enclosure rating IP: IP67")
    enclosure_match = re.search(r'Enclosure rating IP:\s*([^,]+)', notes_str)
    if enclosure_match:
        extracted['enclosure'] = enclosure_match.group(1).strip()

    # Extract electrical connection
    elec_conn_match = re.search(r'Electrical connection:\s*([^,]+)', notes_str)
    if elec_conn_match:
        extracted['electrical_connection'] = elec_conn_match.group(1).strip()

    return extracted

def calculate_completeness(product):
    """Calculate data completeness score (0-100)"""
    critical_fields = [
        'model_number', 'inlet_connection_type', 'inlet_size_in',
        'voltage_ac', 'max_working_pressure_psi'
    ]

    filled = sum(1 for field in critical_fields if product.get(field) is not None)
    return (filled / len(critical_fields)) * 100

def import_danfoss_products(db_path, excel_path):
    """Import Danfoss products from Excel"""

    print(f"\n{'='*70}")
    print(f"IMPORTING DANFOSS PRODUCTS")
    print(f"{'='*70}")
    print(f"Database: {db_path}")
    print(f"Excel file: {excel_path}")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get Danfoss manufacturer ID
    cursor.execute("SELECT id FROM manufacturers WHERE name = 'danfoss'")
    danfoss_id = cursor.fetchone()[0]

    # Read Excel
    df = pd.read_excel(excel_path)
    print(f"Loaded {len(df)} rows from Excel")

    imported = 0
    skipped = 0

    for idx, row in df.iterrows():
        try:
            # FIX: Use "Product Type" column for model number (e.g., "EVR 18"), NOT "Type designation"
            model = clean_text(row.get('Product Type'))
            if not model:
                skipped += 1
                continue

            # Extract core fields
            # First get notes to parse additional data from it
            notes_text = clean_text(row.get('Short description')) or clean_text(row.get('Comments')) or clean_text(row.get('Further information'))
            notes_data = extract_from_notes(notes_text)

            product = {
                'manufacturer_id': danfoss_id,
                'product_code': clean_text(row.get('<ID>')),  # Actual Danfoss order code (e.g., '042N2208')
                'model_number': clean_text(row.get('<ID>')),  # Use order code as model_number (NOT NULL constraint)
                'product_name': clean_text(row.get('Product name')),
                'series': model,  # Product Type (e.g., 'EVR 18', 'BV024B') -> series
                'product_type': determine_product_type(row),

                # Physical - Handle inlet/outlet for valves
                'inlet_connection_type': normalize_connection_type(row.get('Inlet connection type')) or normalize_connection_type(row.get('Connection type')),
                'inlet_size_in': extract_size_inches(row.get('Inlet size [in]'), row.get('Inlet size [mm]')) or extract_size_inches(row.get('Connection size [in]'), row.get('Connection size [mm]')),
                'outlet_connection_type': normalize_connection_type(row.get('Outlet connection type')) or normalize_connection_type(row.get('Connection type')),
                'outlet_size_in': extract_size_inches(row.get('Outlet size [in]'), row.get('Outlet size [mm]')) or extract_size_inches(row.get('Connection size [in]'), row.get('Connection size [mm]')),

                # Legacy fields
                'connection_type': normalize_connection_type(row.get('Connection type')),
                'connection_size_in': extract_size_inches(row.get('Connection size [in]'), row.get('Connection size [mm]')),
                'port_size_in': None,  # Danfoss doesn't use port_size
                'orifice_size_mm': extract_orifice_size(row),

                # Electrical - Use direct columns first, fall back to notes extraction
                'voltage_ac': extract_float(row.get('Supply voltage [V] AC')) or notes_data.get('voltage_ac'),
                'voltage_dc': extract_float(row.get('Supply voltage [V] DC')) or notes_data.get('voltage_dc'),
                'voltage_range': clean_text(row.get('Supply voltage [V] AC')) or clean_text(row.get('Supply voltage [V] DC')) or notes_data.get('voltage_range'),
                'frequency_hz': extract_float(row.get('Frequency [Hz]')) or notes_data.get('frequency_hz'),
                'frequency_range': clean_text(row.get('Frequency [Hz]')) or notes_data.get('frequency_range'),
                'power_watts': extract_power(row),

                # Additional Product Information - Use direct columns first, fall back to notes extraction
                'enclosure': clean_text(row.get('Enclosure rating IP')) or clean_text(row.get('Enclosure rating Nema (~)')) or notes_data.get('enclosure'),
                'coil_compatibility': clean_text(row.get('Coil')) or clean_text(row.get('Coil type')) or clean_text(row.get('Coil option')),
                'notes': notes_text,

                # Pressure (convert bar to PSI)
                'max_working_pressure_psi': bar_to_psi(extract_float(row.get('Max. Working Pressure [bar]'))),
                'max_diff_pressure_psi': bar_to_psi(extract_float(row.get('MaxOPD [bar]'))),
                'min_diff_pressure_psi': bar_to_psi(extract_float(row.get('MinODP [bar]'))),

                # Temperature (already in Celsius)
                'medium_temp_min_c': extract_float(row.get('Medium temperature range [°C] [min]')),
                'medium_temp_max_c': extract_float(row.get('Medium temperature range [°C] [max]')),
                'ambient_temp_min_c': extract_float(row.get('Ambient temperature range [°C] [min]')),
                'ambient_temp_max_c': extract_float(row.get('Ambient temperature range [°C] [max]')),

                # Flow
                'cv_value': extract_float(row.get('Cv value [gal/min]')),
                'kv_value': extract_float(row.get('Kv value [m³/h]')),

                # Materials
                'body_material': clean_text(row.get('Body material')),
                'seal_material': clean_text(row.get('Seal Material')),

                # Application
                'valve_operation': normalize_valve_operation(row.get('Valve operation')),
            }

            # Calculate completeness
            product['data_completeness'] = calculate_completeness(product)

            # Insert product
            cursor.execute("""
                INSERT OR REPLACE INTO products (
                    manufacturer_id, product_code, model_number, product_name, series, product_type,
                    inlet_connection_type, inlet_size_in, outlet_connection_type, outlet_size_in,
                    connection_type, connection_size_in, port_size_in, orifice_size_mm,
                    voltage_ac, voltage_dc, voltage_range, frequency_hz, frequency_range, power_watts,
                    enclosure, coil_compatibility, notes,
                    max_working_pressure_psi, max_diff_pressure_psi, min_diff_pressure_psi,
                    medium_temp_min_c, medium_temp_max_c, ambient_temp_min_c, ambient_temp_max_c,
                    cv_value, kv_value, body_material, seal_material, valve_operation,
                    data_completeness
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                product['manufacturer_id'], product['product_code'], product['model_number'],
                product['product_name'], product['series'], product['product_type'],
                product['inlet_connection_type'], product['inlet_size_in'],
                product['outlet_connection_type'], product['outlet_size_in'],
                product['connection_type'], product['connection_size_in'],
                product['port_size_in'], product['orifice_size_mm'],
                product['voltage_ac'], product['voltage_dc'], product['voltage_range'],
                product['frequency_hz'], product['frequency_range'], product['power_watts'],
                product['enclosure'], product['coil_compatibility'], product['notes'],
                product['max_working_pressure_psi'], product['max_diff_pressure_psi'], product['min_diff_pressure_psi'],
                product['medium_temp_min_c'], product['medium_temp_max_c'],
                product['ambient_temp_min_c'], product['ambient_temp_max_c'],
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
            refrigerants = clean_text(row.get('Refrigerants'))
            if refrigerants:
                # Delete existing
                cursor.execute("DELETE FROM product_refrigerants WHERE product_id = ?", (product_id,))

                # Insert new - handle comma and slash separators, normalize R-404 -> R404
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
            print(f"  Error importing row {idx} ({model}): {e}")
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
    if len(sys.argv) < 2:
        print("Usage: python import_danfoss.py <excel_file>")
        print("\nExample:")
        print("  python import_danfoss.py danfoss_data/Solenoid_Valves\\ extract_06102025.xlsx")
        sys.exit(1)

    db_path = 'database/products.db'
    excel_path = sys.argv[1]

    # Check if files exist
    if not Path(excel_path).exists():
        print(f"[ERROR] Excel file not found: {excel_path}")
        sys.exit(1)

    if not Path(db_path).exists():
        print(f"[ERROR] Database not found: {db_path}")
        print(f"Run 'python database/init_db.py' first to create the database")
        sys.exit(1)

    import_danfoss_products(db_path, excel_path)
