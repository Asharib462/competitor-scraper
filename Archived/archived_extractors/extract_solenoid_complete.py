"""
Complete Solenoid Data Extractor
Extracts ALL solenoid valve and coil data from documents with full specifications.
No summarization - captures every detail, removes duplicates.
"""

import os
import json
import anthropic
import pandas as pd
from docx import Document
from pathlib import Path
import sys

def extract_all_content_from_docx(docx_path: str) -> str:
    """Extract ALL content from Word document including text and tables."""
    print(f"Reading document: {docx_path}")

    doc = Document(docx_path)
    full_content = ""

    # Extract paragraphs
    for para in doc.paragraphs:
        if para.text.strip():
            full_content += para.text + "\n"

    # Extract all tables with structure preserved
    print(f"Found {len(doc.tables)} tables")
    for table_idx, table in enumerate(doc.tables, 1):
        full_content += f"\n\n=== TABLE {table_idx} ===\n"
        full_content += f"Rows: {len(table.rows)}, Columns: {len(table.columns)}\n\n"

        for row_idx, row in enumerate(table.rows):
            row_data = []
            for cell in row.cells:
                cell_text = cell.text.strip().replace('\n', ' ')
                row_data.append(cell_text)
            full_content += " | ".join(row_data) + "\n"

    print(f"Extracted {len(full_content)} characters total")
    return full_content


def extract_solenoid_data_complete(content: str, source_file: str, api_key: str) -> pd.DataFrame:
    """Use Claude to extract ALL solenoid valve and coil data with complete specifications."""

    print(f"\n{'='*70}")
    print("EXTRACTING COMPLETE SOLENOID DATA WITH CLAUDE")
    print(f"{'='*70}\n")

    client = anthropic.Anthropic(api_key=api_key)

    # Process in chunks if needed
    max_chars = 150000
    all_products = []

    if len(content) > max_chars:
        chunks = [content[i:i+max_chars] for i in range(0, len(content), max_chars)]
        print(f"Document split into {len(chunks)} chunks for processing\n")
    else:
        chunks = [content]

    for chunk_idx, chunk in enumerate(chunks, 1):
        print(f"Processing chunk {chunk_idx}/{len(chunks)}...")

        prompt = f"""You are extracting COMPLETE data for solenoid valves and solenoid coils from a technical catalog.

CRITICAL REQUIREMENTS:
1. Extract ONLY solenoid valve and solenoid coil products (ignore other products)
2. Include EVERY specification for each product - do not summarize or skip any data
3. Extract from both text descriptions AND tables
4. Include all variants (normally open/closed, with/without manual stem, different voltages, etc.)

FOR EACH SOLENOID PRODUCT, EXTRACT ALL OF:
- Model/Part number (e.g., A3P1, E6S140, B9S2, MKC-1)
- Product type (valve or coil)
- Series (A, B, E, etc.)
- Application (refrigeration, air conditioning, etc.)
- Valve type (normally open, normally closed, with/without manual lift stem)
- Connection type (flare, solder, NPT, ODF, etc.)
- Connection size (inches)
- Port size (inches)
- Cv factor
- Pressure ratings (MOPD, MWP, operating pressure, etc.)
- Compatible refrigerants (R22, R134a, R404A, R407C, R502, R507, etc.)
- Capacity ratings at different pressure drops (1, 2, 3, 4, 5 psi) for each refrigerant
- Capacity at different temperatures (40°F, 20°F, 0°F, -20°F, -40°F, etc.)
- Voltage specifications (AC/DC, voltage ranges)
- Power consumption (watts)
- Temperature ranges (fluid temp, ambient temp)
- Materials (body, seating, springs, etc.)
- Dimensions
- Coil specifications (for replacement coils)
- Any other technical specifications

IMPORTANT DATA QUALITY RULES:
- If a valve has multiple capacity values for different refrigerants, create separate columns for each
- Preserve all numerical values with units
- Keep valve variants as separate entries (e.g., A3P1 normally closed vs A3P1 normally open)
- Extract complete capacity tables (all pressure drops, all refrigerants)

Return data as a JSON array. Each object should include ALL fields found. Use these field names:
{{
  "source_file": "{source_file}",
  "product_type": "valve" or "coil",
  "model_number": "...",
  "series": "...",
  "valve_type": "normally_closed" or "normally_open",
  "manual_lift_stem": "yes" or "no",
  "application": "...",
  "connection_type": "...",
  "connection_size_inches": "...",
  "port_size_inches": "...",
  "cv_factor": "...",
  "mopd_psi": "...",
  "pressure_rating_psi": "...",
  "refrigerants": "list of compatible refrigerants",
  "capacity_r22_1psi": "...",
  "capacity_r22_2psi": "...",
  "capacity_r22_3psi": "...",
  "capacity_r22_4psi": "...",
  "capacity_r22_5psi": "...",
  "capacity_r134a_1psi": "...",
  "capacity_r134a_2psi": "...",
  "capacity_r134a_3psi": "...",
  "capacity_r134a_4psi": "...",
  "capacity_r134a_5psi": "...",
  "capacity_r404a_1psi": "...",
  "capacity_r404a_2psi": "...",
  "capacity_r404a_3psi": "...",
  "capacity_r404a_4psi": "...",
  "capacity_r404a_5psi": "...",
  "capacity_r407c_1psi": "...",
  "capacity_r407c_2psi": "...",
  "capacity_r407c_3psi": "...",
  "capacity_r407c_4psi": "...",
  "capacity_r407c_5psi": "...",
  "capacity_r502_1psi": "...",
  "capacity_r502_2psi": "...",
  "capacity_r502_3psi": "...",
  "capacity_r502_4psi": "...",
  "capacity_r502_5psi": "...",
  "capacity_r507_1psi": "...",
  "capacity_r507_2psi": "...",
  "capacity_r507_3psi": "...",
  "capacity_r507_4psi": "...",
  "capacity_r507_5psi": "...",
  "suction_capacity_40f": "...",
  "suction_capacity_20f": "...",
  "suction_capacity_0f": "...",
  "suction_capacity_minus20f": "...",
  "suction_capacity_minus40f": "...",
  "discharge_capacity_2psi": "...",
  "discharge_capacity_5psi": "...",
  "discharge_capacity_10psi": "...",
  "discharge_capacity_25psi": "...",
  "discharge_capacity_50psi": "...",
  "discharge_capacity_100psi": "...",
  "voltage_ac": "...",
  "voltage_dc": "...",
  "power_consumption_watts": "...",
  "fluid_temp_range": "...",
  "ambient_temp_range": "...",
  "material_body": "...",
  "material_seating": "...",
  "material_other": "...",
  "dimensions": "...",
  "coil_compatibility": "...",
  "additional_specs": "..."
}}

Use null for any field not found. Include ALL products found.

Document content (Chunk {chunk_idx}):
{chunk}

Return ONLY valid JSON array."""

        try:
            response = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=16000,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = response.content[0].text.strip()

            # Parse JSON
            import re
            if response_text.startswith('['):
                data = json.loads(response_text)
            else:
                json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                else:
                    print(f"  Warning: No JSON found in chunk {chunk_idx}")
                    continue

            all_products.extend(data)
            print(f"  ✓ Extracted {len(data)} products from chunk {chunk_idx}")

        except Exception as e:
            print(f"  Error processing chunk {chunk_idx}: {e}")
            continue

    if not all_products:
        print("\nNo solenoid products extracted!")
        return pd.DataFrame()

    # Create DataFrame
    df = pd.DataFrame(all_products)

    print(f"\n{'='*70}")
    print(f"TOTAL EXTRACTED: {len(df)} solenoid products")
    print(f"{'='*70}")

    return df


def clean_and_deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    """Remove duplicates and clean data."""
    print(f"\nCleaning data...")
    print(f"  Before cleaning: {len(df)} rows")

    # Remove exact duplicates
    df = df.drop_duplicates()

    # Remove duplicates based on key fields
    if 'model_number' in df.columns:
        # Keep first occurrence of each model
        df = df.drop_duplicates(subset=['model_number', 'valve_type', 'manual_lift_stem'], keep='first')

    print(f"  After cleaning: {len(df)} rows")
    print(f"  Removed {len(df) - len(df)} duplicate entries")

    return df


def main():
    # Check for API key
    api_key = os.environ.get('ANTHROPIC_API_KEY')
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set")
        print("Please run: export ANTHROPIC_API_KEY='your-key'")
        sys.exit(1)

    # Document to process
    docx_file = "catalogs/datasheet3.docx"

    if not os.path.exists(docx_file):
        print(f"ERROR: File not found: {docx_file}")
        sys.exit(1)

    print(f"\n{'='*70}")
    print("COMPLETE SOLENOID DATA EXTRACTION")
    print(f"{'='*70}\n")

    # Step 1: Extract all content
    content = extract_all_content_from_docx(docx_file)

    # Step 2: Extract solenoid data with Claude
    df = extract_solenoid_data_complete(content, Path(docx_file).name, api_key)

    if df.empty:
        print("\nNo data extracted. Exiting.")
        sys.exit(1)

    # Step 3: Clean and deduplicate
    df = clean_and_deduplicate(df)

    # Step 4: Export to Excel
    output_file = "solenoid_complete_data.xlsx"
    print(f"\nExporting to Excel: {output_file}")

    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Solenoid_Products', index=False)

        # Auto-adjust column widths
        worksheet = writer.sheets['Solenoid_Products']
        for idx, col in enumerate(df.columns):
            max_length = min(max(df[col].astype(str).apply(len).max(), len(col)) + 2, 50)
            col_letter = chr(65 + idx) if idx < 26 else chr(65 + idx//26 - 1) + chr(65 + idx%26)
            worksheet.column_dimensions[col_letter].width = max_length

    print(f"\n{'='*70}")
    print("EXTRACTION COMPLETE!")
    print(f"{'='*70}")
    print(f"\nFile: {output_file}")
    print(f"Total products: {len(df)}")
    if 'product_type' in df.columns:
        print(f"Product types: {df['product_type'].value_counts().to_dict()}")
    if 'model_number' in df.columns:
        print(f"Unique models: {df['model_number'].nunique()}")
    print()


if __name__ == "__main__":
    main()
