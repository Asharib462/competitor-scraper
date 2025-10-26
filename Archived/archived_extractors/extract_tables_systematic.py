"""
Systematic Table Extractor for Solenoid Valve Data
Parses complex capacity tables with all specifications preserved.
"""

import pandas as pd
from docx import Document
from pathlib import Path
import re

def parse_capacity_table(table, table_num):
    """Parse a solenoid valve capacity table systematically."""

    rows_data = []

    # Extract all cells into a 2D array
    table_array = []
    for row in table.rows:
        row_data = [cell.text.strip().replace('\n', ' ') for cell in row.cells]
        table_array.append(row_data)

    if len(table_array) < 6:
        return []  # Skip tables that are too small

    # Identify header structure (rows 1-5 typically)
    # Row 3 contains refrigerant types
    # Row 5 contains pressure drop values

    try:
        refrigerant_row = table_array[2] if len(table_array) > 2 else []
        pressure_row = table_array[4] if len(table_array) > 4 else []
        valve_type_row = table_array[4] if len(table_array) > 4 else []  # Row 5 has valve types

        # Start extracting data from row 6 onwards (index 5)
        for row_idx in range(5, len(table_array)):
            row_data = table_array[row_idx]

            # Check if this row has valve models (columns 0-5)
            valve_models = row_data[0:6]

            # Look for actual model numbers (not empty, not "---")
            valid_models = [m for m in valve_models if m and m != '---' and not m.startswith('CONNECTIONS')]

            if not valid_models:
                continue  # Skip rows without valid models

            # Extract valve specifications
            connection = row_data[6] if len(row_data) > 6 else ""
            port_size = row_data[7] if len(row_data) > 7 else ""

            # Extract capacity values (columns 8+)
            capacity_values = row_data[8:] if len(row_data) > 8 else []

            # Map capacity values to refrigerants and pressure drops
            capacity_dict = {}
            for col_idx, value in enumerate(capacity_values):
                if value and value not in ['TONS OF REFRIGERATION', 'PRESSURE DROP — psi*', '---']:
                    # Get refrigerant from header row
                    ref_col_idx = col_idx + 8
                    refrigerant = refrigerant_row[ref_col_idx] if ref_col_idx < len(refrigerant_row) else ""
                    pressure = pressure_row[ref_col_idx] if ref_col_idx < len(pressure_row) else ""

                    # Clean refrigerant name
                    refrigerant = refrigerant.replace(' ', '').upper()
                    if refrigerant and refrigerant not in ['TONSOFREFRIGERATION', 'PRESSUREDROP—PSI*']:
                        # Create column name
                        col_name = f"capacity_{refrigerant}_{pressure}psi" if pressure.isdigit() else f"capacity_{refrigerant}"
                        capacity_dict[col_name] = value

            # Create entry for each valid model in this row
            for model_col_idx, model in enumerate(valve_models):
                if model and model != '---' and not model.startswith('CONNECTIONS'):
                    # Determine valve configuration based on column position
                    series_info = table_array[1][model_col_idx] if len(table_array) > 1 else ""
                    manual_stem = table_array[2][model_col_idx] if len(table_array) > 2 else ""
                    valve_config = table_array[4][model_col_idx] if len(table_array) > 4 else ""

                    entry = {
                        'table_number': table_num,
                        'model_number': model,
                        'series': series_info,
                        'manual_lift_stem': 'yes' if 'With Manual' in manual_stem else 'no',
                        'valve_type': 'normally_open' if 'Open' in valve_config else 'normally_closed',
                        'connection_type': connection,
                        'port_size_inches': port_size,
                        **capacity_dict  # Add all capacity values
                    }

                    rows_data.append(entry)

        return rows_data

    except Exception as e:
        print(f"  Error parsing table {table_num}: {e}")
        return []


def extract_all_valve_data(docx_path):
    """Extract all valve data from all tables in the document."""

    print(f"\n{'='*70}")
    print("SYSTEMATIC TABLE EXTRACTION")
    print(f"{'='*70}\n")

    print(f"Reading: {docx_path}")
    doc = Document(docx_path)

    print(f"Found {len(doc.tables)} tables\n")

    all_valve_data = []

    for table_idx, table in enumerate(doc.tables, 1):
        print(f"Processing Table {table_idx}/{len(doc.tables)}...", end='')

        valve_data = parse_capacity_table(table, table_idx)

        if valve_data:
            all_valve_data.extend(valve_data)
            print(f" ✓ Extracted {len(valve_data)} valve entries")
        else:
            print(" (no valve data)")

    return all_valve_data


def main():
    docx_file = "catalogs/datasheet3.docx"

    # Extract all valve data
    valve_data = extract_all_valve_data(docx_file)

    if not valve_data:
        print("\nNo valve data extracted!")
        return

    # Convert to DataFrame
    df = pd.DataFrame(valve_data)

    print(f"\n{'='*70}")
    print(f"EXTRACTION SUMMARY")
    print(f"{'='*70}")
    print(f"Total entries: {len(df)}")
    print(f"Unique models: {df['model_number'].nunique()}")
    print(f"Total columns: {len(df.columns)}")

    # Remove duplicates based on model and configuration
    print(f"\nRemoving duplicates...")
    df_clean = df.drop_duplicates(subset=['model_number', 'valve_type', 'manual_lift_stem', 'connection_type'])
    print(f"After deduplication: {len(df_clean)} entries")

    # Export to Excel
    output_file = "solenoid_valves_complete.xlsx"
    print(f"\nExporting to: {output_file}")

    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        df_clean.to_excel(writer, sheet_name='Valves', index=False)

        # Auto-adjust columns
        worksheet = writer.sheets['Valves']
        for idx, col in enumerate(df_clean.columns):
            max_len = min(max(df_clean[col].astype(str).apply(len).max(), len(col)) + 2, 50)
            col_letter = chr(65 + idx) if idx < 26 else chr(65 + idx//26 - 1) + chr(65 + idx%26)
            try:
                worksheet.column_dimensions[col_letter].width = max_len
            except:
                pass

    print(f"\n{'='*70}")
    print("COMPLETE!")
    print(f"{'='*70}")
    print(f"\nFile: {output_file}")
    print(f"Entries: {len(df_clean)}")
    print(f"Models: {sorted(df_clean['model_number'].unique())[:20]}...")
    print()


if __name__ == "__main__":
    main()
