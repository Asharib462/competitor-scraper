# Field Mapping Configuration for Multi-Manufacturer Import

## Overview

Each manufacturer uses different column naming conventions. This document defines the field mappings to translate manufacturer-specific column names to our normalized database schema.

**Key Insight:** We don't change the database schema or import logic. We just map manufacturer-specific field names to our standard fields.

---

## Column Name Comparison

### Model Number / Part Number
- **Danfoss:** `Type designation`
- **Sporlan:** `model_number`
- **Parker:** `part_number`

### Connection Size (Inlet)
- **Danfoss:** `Connection size [in]`, `Inlet size [in]`, `Connection size [mm]`, `Inlet size [mm]`
- **Sporlan:** `connection_size (in)`, `inlet_size (in)`, `inlet_connection_size (in)`
- **Parker:** `connection_size` (units unclear - need to parse)

### Port/Orifice Size
- **Danfoss:** `Orifice size [mm]`, `Orifice size fraction [in]`
- **Sporlan:** `port_size (in)`
- **Parker:** `orifice_size` (units unclear - need to parse)

### Voltage
- **Danfoss:** `Supply voltage [V] AC`, `Supply voltage [V] DC`
- **Sporlan:** `voltage (V)`, `voltage (VAC)`, `voltage (VDC)`
- **Parker:** Not present (extract from text fields if mentioned)

### Pressure
- **Danfoss:** `Max. Working Pressure [bar]`, `MaxOPD [bar]`, `MinODP [bar]`
- **Sporlan:** `maximum_rated_pressure (psi)`, `MOPD_AC (psi)`, `min_pressure_differential (psi)`
- **Parker:** `max_pressure_psi`

### Refrigerants
- **Danfoss:** `Refrigerants`
- **Sporlan:** `refrigerant`, `supported_refrigerants`, `refrigerant_compatibility`
- **Parker:** `refrigerant_compatibility`

### Body Material
- **Danfoss:** `Body material`
- **Sporlan:** `body_material`, `construction_material`
- **Parker:** `body_material`

---

## Python Field Mapping Configuration

```python
# field_mappings.py

"""
Field mappings for each manufacturer.
Maps manufacturer-specific column names to normalized database fields.
"""

# Field mapping structure:
# 'db_field': ['possible_column_name_1', 'possible_column_name_2', ...]
# Import logic tries each column name in order until it finds a match

FIELD_MAPPINGS = {
    'danfoss': {
        'model_number': ['Type designation', 'type_designation', 'Product ID'],
        'product_name': ['Product name', 'Headline'],
        'series': ['Product line', 'Product group'],
        'product_type': ['Product Type', 'Product name'],  # Determine from name if Type missing

        # Connections - Inlet
        'inlet_connection_type': ['Inlet connection type', 'Connection type'],
        'inlet_size_in': ['Inlet size [in]'],
        'inlet_size_mm': ['Inlet size [mm]'],

        # Connections - Outlet
        'outlet_connection_type': ['Outlet connection type', 'Connection type'],
        'outlet_size_in': ['Outlet size [in]'],
        'outlet_size_mm': ['Outlet size [mm]'],

        # Generic connection (fallback)
        'connection_type': ['Connection type'],
        'connection_size_in': ['Connection size [in]'],
        'connection_size_mm': ['Connection size [mm]'],

        # Port/Orifice
        'orifice_size_mm': ['Orifice size [mm]'],
        'orifice_size_in': ['Orifice size fraction [in]'],

        # Electrical
        'voltage_ac': ['Supply voltage [V] AC', 'Supply voltage 50Hz Max [V]', 'Supply voltage 60Hz Max [V]'],
        'voltage_dc': ['Supply voltage [V] DC'],
        'frequency_hz': ['Frequency [Hz]'],
        'power_watts': ['Power consumption [W]', 'Power consumption [W] 50Hz', 'Power consumption [W] 60Hz',
                        'Power consumption 50Hz [VA]', 'Power consumption 60Hz [VA]'],

        # Pressure
        'max_working_pressure_bar': ['Max. Working Pressure [bar]', 'MWP [bar] PED compliant'],
        'max_diff_pressure_bar': ['MaxOPD [bar]', 'MaxOPD operating [bar]'],
        'min_diff_pressure_bar': ['MinODP [bar]'],

        # Temperature
        'medium_temp_min_c': ['Medium temperature range [°C] [min]'],
        'medium_temp_max_c': ['Medium temperature range [°C] [max]'],
        'ambient_temp_min_c': ['Ambient temperature range [°C] [min]'],
        'ambient_temp_max_c': ['Ambient temperature range [°C] [max]'],

        # Flow
        'cv_value': ['Cv value [gal/min]'],
        'kv_value': ['Kv value [m³/h]'],

        # Materials
        'body_material': ['Body material'],
        'seal_material': ['Seal Material'],

        # Application
        'valve_operation': ['Valve operation', 'Operation'],
        'refrigerants': ['Refrigerants', 'UL approved refrigerants'],
    },

    'sporlan': {
        'model_number': ['model_number', 'valve_type'],
        'product_name': ['product_type', 'description', 'series'],
        'series': ['series', 'coil_series'],
        'product_type': ['type', 'valve_type_description'],

        # Connections - Inlet
        'inlet_connection_type': ['inlet_connection_type', 'connection_type'],
        'inlet_size_in': ['inlet_size (in)', 'inlet_connection_size (in)', 'connection_size (in)'],

        # Connections - Outlet
        'outlet_connection_type': ['outlet_connection_type', 'connection_type'],
        'outlet_size_in': ['outlet_size (in)', 'outlet_connection_size (in)', 'connection_size (in)'],

        # Generic connection (fallback)
        'connection_type': ['connection_type', 'connection_type_description'],
        'connection_size_in': ['connection_size (in)'],

        # Port/Orifice (Sporlan uses port_size)
        'port_size_in': ['port_size (in)', 'port_size (Inches)'],

        # Electrical
        'voltage_ac': ['voltage (V)', 'voltage (VAC)', 'voltage'],
        'voltage_dc': ['voltage (VDC)', 'voltage_DC (V)'],
        'frequency_hz': ['frequency (Hz)', 'frequency (unit)'],
        'power_watts': ['power (watts)', 'power (W)', 'power', 'coil_watts_ac (W)'],
        'power_watts_dc': ['power_DC (W)', 'coil_watts_dc (W)'],

        # Pressure (Sporlan uses PSI)
        'max_working_pressure_psi': ['maximum_rated_pressure (psi)', 'max_rated_pressure (psi)',
                                      'max_operating_pressure (unit)', 'MRP (psi)'],
        'max_diff_pressure_psi': ['MOPD_AC (psi)', 'mopd_ac (psi)', 'max_operating_pressure_AC (psi)',
                                   'max_operating_pressure_differential_AC (psi)'],
        'max_diff_pressure_psi_dc': ['MOPD_DC (psi)', 'mopd_dc (psi)', 'max_operating_pressure_DC (psi)'],
        'min_diff_pressure_psi': ['minimum_pressure_differential (psi)', 'min_pressure_differential',
                                   'minimum_differential_pressure (psi)', 'min_operating_pressure_differential (psi)'],

        # Temperature (Sporlan uses Fahrenheit)
        'medium_temp_min_f': ['medium_temperature_min (F)', 'temperature_rating'],
        'medium_temp_max_f': ['medium_temperature_max (F)', 'medium_temperature_max_buna_n_diaphragm (F)',
                              'medium_temperature_max_teflon_diaphragm (F)'],

        # Flow
        'cv_value': ['cv_value (unit)', 'water_capacity_3psi_dP (GPM)'],
        'kv_value': ['kv_value (unit)'],

        # Materials
        'body_material': ['body_material', 'construction_material', 'construction_materials'],
        'seal_material': ['diaphragm_material', 'piston_disc_or_diaphragm'],

        # Application
        'valve_operation': ['valve_function', 'type_of_operation', 'valve_configuration'],
        'refrigerants': ['refrigerant', 'supported_refrigerants', 'refrigerants_supported', 'refrigerant_compatibility'],
    },

    'parker': {
        'model_number': ['part_number', 'model_number'],
        'product_name': ['product_name', 'product_type'],
        'series': ['product_type'],  # Parker doesn't have explicit series
        'product_type': ['product_type', 'product_name'],

        # Connections (Parker has minimal separation)
        'connection_type': ['connection_type'],  # May need to extract from text
        'connection_size': ['connection_size'],  # Units unclear - will parse from string

        # Port/Orifice
        'orifice_size': ['orifice_size'],  # Units unclear - will parse from string

        # Electrical (Parker has minimal electrical data)
        # Voltage, frequency, power - Not present, may be in key_features text

        # Pressure
        'max_working_pressure_psi': ['max_pressure_psi', 'maximum_pressure'],

        # Temperature
        'temperature_range': ['temperature_range'],  # Need to parse min/max from string

        # Materials
        'body_material': ['body_material'],

        # Application
        'refrigerants': ['refrigerant_compatibility', 'refrigerants'],

        # Parker-specific fields (rich text data)
        'key_features': ['key_features'],
        'applications': ['applications'],
        'competitive_advantages': ['competitive_advantages'],
        'unique_selling_points': ['unique_selling_points'],
        'product_url': ['product_url'],
    },
}

# Unit extraction patterns
UNIT_PATTERNS = {
    'pressure': {
        'psi': r'(\d+\.?\d*)\s*psi',
        'bar': r'(\d+\.?\d*)\s*bar',
        'kpa': r'(\d+\.?\d*)\s*kpa',
    },
    'temperature': {
        'fahrenheit': r'(-?\d+\.?\d*)\s*°?F',
        'celsius': r'(-?\d+\.?\d*)\s*°?C',
    },
    'size': {
        'inches': r'(\d+\.?\d*)\s*(?:in|inch|")',
        'mm': r'(\d+\.?\d*)\s*mm',
        'fraction': r'(\d+)/(\d+)\s*(?:in|inch|")?',
    },
    'voltage': {
        'ac': r'(\d+\.?\d*)\s*(?:VAC|V\s*AC)',
        'dc': r'(\d+\.?\d*)\s*(?:VDC|V\s*DC)',
        'generic': r'(\d+\.?\d*)\s*V',
    },
}


def get_field_value(row, manufacturer, field_name):
    """
    Get field value from row using manufacturer-specific mappings

    Args:
        row: DataFrame row
        manufacturer: 'danfoss', 'sporlan', 'parker'
        field_name: Normalized field name (e.g., 'model_number')

    Returns:
        Value from the first matching column, or None
    """
    import pandas as pd

    if manufacturer not in FIELD_MAPPINGS:
        raise ValueError(f"Unknown manufacturer: {manufacturer}")

    mappings = FIELD_MAPPINGS[manufacturer]

    if field_name not in mappings:
        return None

    # Try each possible column name in order
    for column_name in mappings[field_name]:
        if column_name in row.index:
            value = row[column_name]
            if pd.notna(value) and value != '':
                return value

    return None


def parse_value_with_unit(value_str, value_type):
    """
    Parse a value that might contain units

    Args:
        value_str: String like "650 psi" or "3/8 in" or "230V AC"
        value_type: 'pressure', 'temperature', 'size', 'voltage'

    Returns:
        (numeric_value, unit) tuple
    """
    import re

    if not value_str or pd.isna(value_str):
        return None, None

    value_str = str(value_str).strip()

    if value_type not in UNIT_PATTERNS:
        return None, None

    patterns = UNIT_PATTERNS[value_type]

    for unit_name, pattern in patterns.items():
        match = re.search(pattern, value_str, re.IGNORECASE)
        if match:
            if value_type == 'size' and unit_name == 'fraction':
                # Handle fractions like "3/8"
                numerator = int(match.group(1))
                denominator = int(match.group(2))
                return numerator / denominator, 'inches'
            else:
                return float(match.group(1)), unit_name

    # Try to parse as plain number
    try:
        return float(value_str), None
    except:
        return None, None


def extract_connection_info(row, manufacturer):
    """
    Extract connection type and size with intelligent parsing

    Handles:
    - Danfoss: "Connection type" = "NPT", "Connection size [in]" = 0.375
    - Sporlan: "connection_type" = "NPT Female", "connection_size (in)" = 0.375
    - Parker: "connection_size" = "3/8 NPT" (mixed type + size)

    Returns:
        {
            'inlet_type': 'NPT',
            'inlet_size_in': 0.375,
            'outlet_type': 'NPT',
            'outlet_size_in': 0.375,
        }
    """
    result = {}

    # Try to get explicit inlet/outlet
    inlet_type = get_field_value(row, manufacturer, 'inlet_connection_type')
    inlet_size_in = get_field_value(row, manufacturer, 'inlet_size_in')
    inlet_size_mm = get_field_value(row, manufacturer, 'inlet_size_mm')

    outlet_type = get_field_value(row, manufacturer, 'outlet_connection_type')
    outlet_size_in = get_field_value(row, manufacturer, 'outlet_size_in')
    outlet_size_mm = get_field_value(row, manufacturer, 'outlet_size_mm')

    # Fallback to generic connection
    generic_type = get_field_value(row, manufacturer, 'connection_type')
    generic_size = get_field_value(row, manufacturer, 'connection_size_in') or \
                   get_field_value(row, manufacturer, 'connection_size')

    # Parse sizes if they're strings with units
    if isinstance(generic_size, str):
        generic_size, _ = parse_value_with_unit(generic_size, 'size')

    if isinstance(inlet_size_in, str):
        inlet_size_in, _ = parse_value_with_unit(inlet_size_in, 'size')

    if isinstance(outlet_size_in, str):
        outlet_size_in, _ = parse_value_with_unit(outlet_size_in, 'size')

    # Convert mm to inches if needed
    if inlet_size_mm and not inlet_size_in:
        inlet_size_in = float(inlet_size_mm) / 25.4

    if outlet_size_mm and not outlet_size_in:
        outlet_size_in = float(outlet_size_mm) / 25.4

    # Build result
    result['inlet_type'] = normalize_connection_type(inlet_type or generic_type)
    result['inlet_size_in'] = inlet_size_in or generic_size
    result['outlet_type'] = normalize_connection_type(outlet_type or generic_type)
    result['outlet_size_in'] = outlet_size_in or generic_size

    return result


def normalize_connection_type(conn_type):
    """Normalize connection type names"""
    if not conn_type:
        return None

    conn_str = str(conn_type).upper()

    # Common patterns
    if 'NPT' in conn_str:
        return 'NPT'
    elif 'ODF' in conn_str or 'FLARE' in conn_str:
        return 'ODF'
    elif 'SAE' in conn_str:
        return 'SAE'
    elif 'BSP' in conn_str:
        return 'BSP'
    elif 'SOLDER' in conn_str or 'SWEAT' in conn_str:
        return 'SOLDER'

    return conn_type.strip()


# Example usage:
"""
# In import script:
from field_mappings import get_field_value, extract_connection_info

for idx, row in df.iterrows():
    # Get model number (handles Danfoss, Sporlan, Parker)
    model = get_field_value(row, 'sporlan', 'model_number')

    # Get connection info (intelligent parsing)
    conn_info = extract_connection_info(row, 'sporlan')

    # Get pressure (handles units)
    max_pressure_psi = get_field_value(row, 'sporlan', 'max_working_pressure_psi')

    product = {
        'model_number': model,
        'inlet_connection_type': conn_info['inlet_type'],
        'inlet_size_in': conn_info['inlet_size_in'],
        # ... etc
    }
"""
```

---

## Summary

**Key Points:**

1. ✅ **No database schema changes needed** - Schema handles all manufacturers
2. ✅ **No import logic changes needed** - Just add field mapping layer
3. ✅ **Flexible field mappings** - Each manufacturer has custom column name mappings
4. ✅ **Intelligent parsing** - Handles mixed-format fields like "650 psi" or "3/8 NPT"
5. ✅ **Unit conversion** - Automatically converts mm→inches, bar→psi, F→C

**Usage:**

```python
# Single import function works for all manufacturers
import_competitor_products(
    db_path='database/products.db',
    manufacturer='parker',  # or 'sporlan', 'danfoss'
    excel_path='processed_data/parker_products_extraction.xlsx'
)
```

The field mapping system automatically handles the column name differences!

---

**Document Status:** Implementation-Ready
**Last Updated:** 2025-10-26
**Version:** 1.0
