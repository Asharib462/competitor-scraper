#!/usr/bin/env python3
"""
Import competitor products from JSON analysis files

Handles JSON files from processed_data/ like v24_analysis.json, v28_analysis.json
which contain product_info dictionaries from web scraping.
"""

import json
import sqlite3
import sys
import re
from pathlib import Path

def clean_text(value):
    """Clean text value"""
    if value is None or value == "":
        return None
    return str(value).strip()

def extract_float_from_string(value):
    """Extract first number from a string like '1 3/8\"' or '10 W' or '5/8in(16.00mm)'"""
    if not value:
        return None
    
    # Convert to string
    value_str = str(value).strip()
    
    # Try direct float conversion
    try:
        return float(value_str)
    except:
        pass
    
    # Extract first number using regex
    match = re.search(r'(\d+\.?\d*)', value_str)
    if match:
        try:
            return float(match.group(1))
        except:
            pass
    
    return None

def parse_connection_size(value):
    """
    Parse connection size from strings like:
    - '1 3/8"' -> 1.375 inches
    - '5/8in(16.00mm)' -> 0.625 inches
    - '1-1/4 inch' -> 1.25 inches
    """
    if not value:
        return None
    
    value_str = str(value).strip().lower()
    
    # Remove common text
    value_str = value_str.replace('inch', '').replace('in', '').replace('"', '').strip()
    
    # Handle fractions like "1 3/8" or "1-3/8"
    fraction_match = re.match(r'(\d+)[\s\-]*(\d+)/(\d+)', value_str)
    if fraction_match:
        whole = float(fraction_match.group(1))
        numerator = float(fraction_match.group(2))
        denominator = float(fraction_match.group(3))
        return whole + (numerator / denominator)
    
    # Handle simple fractions like "3/8"
    simple_fraction = re.match(r'(\d+)/(\d+)', value_str)
    if simple_fraction:
        numerator = float(simple_fraction.group(1))
        denominator = float(simple_fraction.group(2))
        return numerator / denominator
    
    # Try direct conversion
    return extract_float_from_string(value_str)

def parse_specs_dict(specs_list):
    """Convert list of spec dictionaries to flat dict"""
    specs = {}
    if not specs_list or not isinstance(specs_list, list):
        return specs
    
    for item in specs_list:
        if isinstance(item, dict):
            for key, value in item.items():
                specs[key] = value
    
    return specs

def parse_voltage(value):
    """Parse voltage from strings like '24 VAC 50/60Hz' or '120 VAC 50/60Hz'"""
    if not value:
        return None, None
    
    value_str = str(value).strip()
    
    # Extract voltage number
    voltage = extract_float_from_string(value_str)
    
    # Determine if AC or DC
    is_ac = 'vac' in value_str.lower() or 'ac' in value_str.lower()
    is_dc = 'vdc' in value_str.lower() or 'dc' in value_str.lower()
    
    if is_ac:
        return voltage, None
    elif is_dc:
        return None, voltage
    else:
        # Default to AC if not specified
        return voltage, None

def parse_pressure(value):
    """Parse pressure from strings like '400 psi, 680 psi' -> take max"""
    if not value:
        return None
    
    value_str = str(value).strip()
    
    # Find all numbers
    numbers = re.findall(r'(\d+)', value_str)
    if numbers:
        # Return the maximum pressure value
        return float(max(numbers, key=lambda x: float(x)))
    
    return None

def detect_manufacturer_from_url(url):
    """Detect manufacturer from product URL"""
    if not url:
        return None
    
    url_lower = url.lower()
    
    if 'parker' in url_lower:
        return 'parker'
    elif 'sporlan' in url_lower:
        return 'sporlan'
    elif 'sanhua' in url_lower:
        return 'sanhua'
    elif 'copeland' in url_lower:
        return 'copeland'
    
    return None

def import_json_products(db_path, json_path, manufacturer=None):
    """
    Import products from JSON analysis files
    
    Args:
        db_path: Path to database
        json_path: Path to JSON file (v24_analysis.json, v28_analysis.json, etc.)
        manufacturer: Manufacturer name (optional, will auto-detect from URL)
    """
    print(f"\n{'='*70}")
    print(f"IMPORTING PRODUCTS FROM JSON")
    print(f"{'='*70}")
    print(f"Database: {db_path}")
    print(f"JSON file: {json_path}")
    
    # Load JSON data
    with open(json_path, 'r', encoding='utf-8') as f:
        products_data = json.load(f)
    
    print(f"Loaded {len(products_data)} products from JSON")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    imported = 0
    skipped = 0
    
    for idx, item in enumerate(products_data):
        try:
            product_info = item.get('product_info', {})
            
            # Get model number
            model_number = product_info.get('part_number')
            if not model_number:
                print(f"  Skipping item {idx}: No part_number found")
                skipped += 1
                continue
            
            # Detect manufacturer if not provided
            if not manufacturer:
                detected_mfr = detect_manufacturer_from_url(product_info.get('product_url'))
                if not detected_mfr:
                    print(f"  Skipping {model_number}: Could not detect manufacturer")
                    skipped += 1
                    continue
                manufacturer = detected_mfr
            
            # Get manufacturer ID from database
            cursor.execute("SELECT id FROM manufacturers WHERE name = ?", (manufacturer.lower(),))
            result = cursor.fetchone()
            if not result:
                print(f"  Error: Manufacturer '{manufacturer}' not found in database")
                skipped += 1
                continue
            
            mfr_id = result[0]
            
            # Parse technical specifications
            specs = parse_specs_dict(product_info.get('technical_specifications', []))
            
            # Extract connection info
            connection_str = specs.get('Connection') or specs.get('Connection Size') or product_info.get('connection_size')
            connection_type_str = specs.get('Connection Type')
            port_size_str = specs.get('Port Size')
            
            # Parse sizes
            connection_size_in = parse_connection_size(connection_str)
            port_size_in = parse_connection_size(port_size_str)
            
            # Connection type
            connection_type = clean_text(connection_type_str) or clean_text(product_info.get('connection_type'))
            
            # Orifice size
            orifice_str = specs.get('Orifice Size') or product_info.get('orifice_size')
            orifice_size_mm = None
            if orifice_str:
                orifice_size_in = parse_connection_size(orifice_str)
                if orifice_size_in:
                    # Convert to mm
                    orifice_size_mm = orifice_size_in * 25.4
            
            # Voltage and power
            voltage_str = specs.get('Input Voltage') or specs.get('Voltage')
            voltage_ac, voltage_dc = parse_voltage(voltage_str)
            
            power_str = specs.get('Power Consumption') or specs.get('Power')
            power_watts = extract_float_from_string(power_str)
            
            # Pressure
            pressure_str = specs.get('Maximum Operating Pressure') or specs.get('Max Pressure')
            max_pressure_psi = parse_pressure(pressure_str)
            
            # Product type
            product_type_str = specs.get('Product Type') or product_info.get('product_type', '')
            product_type = 'valve'  # Default
            if 'coil' in str(product_type_str).lower():
                product_type = 'coil'
            
            # Body material
            body_material = clean_text(specs.get('Body Material') or product_info.get('body_material'))
            
            # Product name
            product_name = clean_text(product_info.get('name'))
            
            # Notes (combine description and short_description)
            notes_parts = []
            if product_info.get('short_description'):
                notes_parts.append(product_info['short_description'])
            if product_info.get('information'):
                # Truncate long HTML info
                info = product_info['information'][:500]
                notes_parts.append(info)
            
            notes = ' | '.join(notes_parts) if notes_parts else None
            
            # Calculate completeness
            critical_fields = [model_number, connection_type, connection_size_in, max_pressure_psi]
            filled = sum(1 for field in critical_fields if field is not None)
            data_completeness = (filled / len(critical_fields)) * 100
            
            # Insert product
            cursor.execute("""
                INSERT OR REPLACE INTO products (
                    manufacturer_id, model_number, product_name, product_type,
                    inlet_connection_type, inlet_size_in, 
                    connection_type, connection_size_in, port_size_in, orifice_size_mm,
                    voltage_ac, voltage_dc, power_watts,
                    max_working_pressure_psi,
                    body_material, notes, data_completeness
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                mfr_id, model_number, product_name, product_type,
                connection_type, connection_size_in,
                connection_type, connection_size_in, port_size_in, orifice_size_mm,
                voltage_ac, voltage_dc, power_watts,
                max_pressure_psi,
                body_material, notes, data_completeness
            ))
            
            imported += 1
            
            if imported % 50 == 0:
                print(f"  Imported {imported} products...")
                conn.commit()
        
        except Exception as e:
            print(f"  Error importing product {idx}: {e}")
            import traceback
            traceback.print_exc()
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
        print("Usage: python import_json_products.py <json_file> [manufacturer]")
        print("\nManufacturers: sporlan, parker, sanhua, copeland (optional - will auto-detect)")
        print("\nExample:")
        print("  python import_json_products.py processed_data/v24_analysis.json")
        print("  python import_json_products.py processed_data/v28_analysis.json parker")
        sys.exit(1)
    
    json_path = sys.argv[1]
    manufacturer = sys.argv[2].lower() if len(sys.argv) > 2 else None
    db_path = 'database/products.db'
    
    # Check if files exist
    if not Path(json_path).exists():
        print(f"[ERROR] JSON file not found: {json_path}")
        sys.exit(1)
    
    if not Path(db_path).exists():
        print(f"[ERROR] Database not found: {db_path}")
        print(f"Run 'python database/init_db.py' first to create the database")
        sys.exit(1)
    
    import_json_products(db_path, json_path, manufacturer)
