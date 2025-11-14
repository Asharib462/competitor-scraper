#!/usr/bin/env python3
"""
DEMO: Automated PDF Data Extraction & Processing Pipeline
==========================================================

This script demonstrates the complete automation of:
1. PDF Data Extraction (using Gemini Vision AI)
2. Data Processing (structuring and cleaning)
3. Database Import (ready for matching)

For demo purposes, we extract just 2 pages from Sporlan's catalog.
"""

import os
import sys
import json
import sqlite3
import pandas as pd
import google.generativeai as genai
import fitz  # PyMuPDF
from PIL import Image
from io import BytesIO
from pathlib import Path
from datetime import datetime

class DemoExtractionPipeline:
    """
    Complete automated extraction and processing pipeline for demo purposes.
    """

    def __init__(self, api_key: str, db_path: str = "database/products.db"):
        """Initialize with Gemini API key and database path."""
        self.api_key = api_key
        self.db_path = db_path
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.5-pro')
        self.extracted_data = []

    def print_header(self, title):
        """Print formatted section header."""
        print(f"\n{'='*70}")
        print(f"{title:^70}")
        print(f"{'='*70}\n")

    def extract_page_data(self, page_image, page_num: int, pdf_page=None):
        """Extract product data from a single PDF page using Gemini Vision."""

        print(f"  📄 Page {page_num}...", end='', flush=True)

        # Step 1: Extract text using OCR
        page_text = ""
        if pdf_page:
            page_text = pdf_page.get_text("text")
            lines = [line.strip() for line in page_text.split('\n') if line.strip()]
            page_text = '\n'.join(lines)

        # Step 2: Extract structured data with Gemini Vision
        prompt = f"""You are extracting product data from a Sporlan solenoid valve catalog page {page_num}.

📄 OCR TEXT FROM PAGE:
{page_text}

Extract ALL valve and coil products with their specifications in JSON format.

REQUIRED FIELDS (if present):
- model_number: Exact model/part number
- product_type: "valve" or "coil"
- series: Product series/family
- connection_type: Connection method (flare, solder, ODF, etc.)
- connection_size_in: Size in inches (extract number only)
- inlet_size_in: Inlet size in inches
- outlet_size_in: Outlet size in inches
- port_size_in: Port/orifice size in inches
- kv_value: Flow coefficient Kv
- cv_value: Flow coefficient Cv
- max_working_pressure_psi: Max operating pressure in PSI
- voltage_ac: AC voltage rating
- voltage_dc: DC voltage rating
- frequency_hz: Frequency in Hz
- power_watts: Power in Watts
- medium_temp_min_c: Min fluid temperature in °C
- medium_temp_max_c: Max fluid temperature in °C

RULES:
- Extract numeric values only (no units in the value)
- Use null for missing fields
- Be precise with model numbers (check OCR text carefully)
- Only extract rows with model numbers

Return ONLY a JSON array, no other text."""

        try:
            response = self.model.generate_content([prompt, page_image])
            response_text = response.text.strip()

            # Parse JSON
            if response_text.startswith('```json'):
                response_text = response_text.replace('```json', '').replace('```', '').strip()
            elif response_text.startswith('```'):
                response_text = response_text.replace('```', '').strip()

            # Try to parse JSON
            import re
            if response_text.startswith('['):
                data = json.loads(response_text)
            else:
                json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                else:
                    data = []

            # Add metadata
            for item in data:
                item['source_page'] = page_num
                item['extraction_date'] = datetime.now().isoformat()

            print(f" ✓ Extracted {len(data)} products")
            return data

        except Exception as e:
            print(f" ✗ Error: {e}")
            return []

    def extract_from_pdf(self, pdf_path: str, start_page: int = 1, end_page: int = 2):
        """
        Step 1: Extract data from specific pages of PDF.

        Args:
            pdf_path: Path to PDF file
            start_page: First page to extract (1-indexed)
            end_page: Last page to extract (1-indexed)
        """

        self.print_header("STEP 1: PDF DATA EXTRACTION")

        print(f"📁 PDF: {pdf_path}")
        print(f"📄 Pages: {start_page} to {end_page}\n")

        try:
            doc = fitz.open(pdf_path)
            print(f"✓ Opened PDF ({len(doc)} total pages)\n")

            # Process specified pages
            for page_num in range(start_page - 1, min(end_page, len(doc))):
                page = doc[page_num]

                # Convert page to image (200 DPI)
                mat = fitz.Matrix(200/72, 200/72)
                pix = page.get_pixmap(matrix=mat)
                img_data = pix.tobytes("png")
                page_image = Image.open(BytesIO(img_data))

                # Extract data
                page_data = self.extract_page_data(page_image, page_num + 1, page)
                self.extracted_data.extend(page_data)

            doc.close()

            print(f"\n✅ Extraction Complete: {len(self.extracted_data)} products extracted")

        except Exception as e:
            print(f"\n❌ Extraction Failed: {e}")
            return False

        return True

    def process_data(self):
        """
        Step 2: Process and structure extracted data.
        """

        self.print_header("STEP 2: DATA PROCESSING")

        if not self.extracted_data:
            print("❌ No data to process")
            return None

        # Convert to DataFrame
        df = pd.DataFrame(self.extracted_data)

        print(f"📊 Created DataFrame:")
        print(f"   - {len(df)} rows")
        print(f"   - {len(df.columns)} columns")
        print(f"   - {df.notna().sum().sum()} non-null values\n")

        # Show sample
        print("📋 Sample Data:")
        if 'model_number' in df.columns:
            sample_cols = ['model_number', 'product_type', 'series']
            sample_cols = [c for c in sample_cols if c in df.columns]
            print(df[sample_cols].head(10).to_string(index=False))

        print(f"\n✅ Processing Complete")

        return df

    def import_to_database(self, df: pd.DataFrame):
        """
        Step 3: Import processed data to database.
        """

        self.print_header("STEP 3: DATABASE IMPORT")

        if df is None or df.empty:
            print("❌ No data to import")
            return False

        try:
            # Get Sporlan manufacturer ID
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("SELECT id FROM manufacturers WHERE name = 'sporlan'")
            result = cursor.fetchone()

            if not result:
                print("⚠️  Sporlan manufacturer not found, creating...")
                cursor.execute("""
                    INSERT INTO manufacturers (name, display_name)
                    VALUES ('sporlan', 'Sporlan Division')
                """)
                manufacturer_id = cursor.lastrowid
            else:
                manufacturer_id = result[0]

            print(f"✓ Manufacturer ID: {manufacturer_id}\n")

            # Import products
            imported_count = 0
            skipped_count = 0

            print("📥 Importing products...")

            for idx, row in df.iterrows():
                model_number = row.get('model_number')

                if not model_number:
                    skipped_count += 1
                    continue

                # Check if product already exists
                cursor.execute("""
                    SELECT id FROM products
                    WHERE model_number = ? AND manufacturer_id = ?
                """, (model_number, manufacturer_id))

                if cursor.fetchone():
                    print(f"   ⏭️  Skipped {model_number} (already exists)")
                    skipped_count += 1
                    continue

                # Prepare data
                product_data = {
                    'manufacturer_id': manufacturer_id,
                    'model_number': model_number,
                    'product_name': row.get('product_name', row.get('product_type', 'valve')),
                    'product_type': row.get('product_type', 'valve'),
                    'series': row.get('series'),
                    'connection_type': row.get('connection_type'),
                    'connection_size_in': row.get('connection_size_in'),
                    'inlet_size_in': row.get('inlet_size_in'),
                    'outlet_size_in': row.get('outlet_size_in'),
                    'port_size_in': row.get('port_size_in'),
                    'kv_value': row.get('kv_value'),
                    'cv_value': row.get('cv_value'),
                    'max_working_pressure_psi': row.get('max_working_pressure_psi'),
                    'voltage_ac': row.get('voltage_ac'),
                    'voltage_dc': row.get('voltage_dc'),
                    'frequency_hz': row.get('frequency_hz'),
                    'power_watts': row.get('power_watts'),
                    'medium_temp_min_c': row.get('medium_temp_min_c'),
                    'medium_temp_max_c': row.get('medium_temp_max_c')
                }

                # Insert
                columns = [k for k, v in product_data.items() if v is not None and pd.notna(v)]
                values = [product_data[k] for k in columns]
                placeholders = ','.join(['?' for _ in columns])

                cursor.execute(f"""
                    INSERT INTO products ({','.join(columns)})
                    VALUES ({placeholders})
                """, values)

                print(f"   ✓ Imported {model_number}")
                imported_count += 1

            conn.commit()
            conn.close()

            print(f"\n✅ Import Complete:")
            print(f"   - {imported_count} products imported")
            print(f"   - {skipped_count} products skipped")

            return True

        except Exception as e:
            print(f"\n❌ Import Failed: {e}")
            if 'conn' in locals():
                conn.close()
            return False

    def export_results(self, df: pd.DataFrame, output_path: str):
        """Export results to Excel for review."""

        if df is None or df.empty:
            return

        print(f"\n📤 Exporting to: {output_path}")

        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            df.to_excel(output_path, index=False, engine='openpyxl')
            print(f"✅ Exported {len(df)} rows")
        except Exception as e:
            print(f"⚠️  Export failed: {e}")

    def run(self, pdf_path: str, start_page: int = 1, end_page: int = 2):
        """
        Run the complete pipeline.
        """

        self.print_header("🚀 AUTOMATED EXTRACTION PIPELINE DEMO")

        print(f"⏱️  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"📁 Source: {pdf_path}")
        print(f"📄 Pages: {start_page}-{end_page}")

        # Step 1: Extract
        if not self.extract_from_pdf(pdf_path, start_page, end_page):
            return

        # Step 2: Process
        df = self.process_data()
        if df is None:
            return

        # Step 3: Import
        self.import_to_database(df)

        # Bonus: Export for review
        output_path = f"demo_output/sporlan_demo_pages_{start_page}-{end_page}.xlsx"
        self.export_results(df, output_path)

        # Final summary
        self.print_header("✅ PIPELINE COMPLETE")
        print(f"⏱️  Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"📊 {len(df)} products extracted and processed")
        print(f"💾 Data imported to database")
        print(f"📤 Results exported to: {output_path}\n")


def main():
    """Main entry point for demo."""

    # Check API key
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        print("\n❌ ERROR: GEMINI_API_KEY not set")
        print("Set it with: export GEMINI_API_KEY='your-key'\n")
        sys.exit(1)

    # PDF configuration
    pdf_file = "catalogs/Sporlan/30-10-Solenoid-Valves.pdf"

    if not os.path.exists(pdf_file):
        print(f"\n❌ ERROR: PDF not found: {pdf_file}\n")
        sys.exit(1)

    # Run pipeline
    pipeline = DemoExtractionPipeline(api_key)

    # Extract pages 10-11 (good example pages with valve data)
    pipeline.run(pdf_file, start_page=10, end_page=11)


if __name__ == "__main__":
    main()
