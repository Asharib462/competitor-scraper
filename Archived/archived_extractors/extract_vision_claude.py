"""
Claude Vision-Based PDF Extractor
Uses Claude's vision API to read PDF pages as images and extract complete table data.
Most accurate method for complex technical tables.
"""

import os
import sys
import json
import base64
import anthropic
import pandas as pd
import fitz  # PyMuPDF
from PIL import Image
from pathlib import Path
from io import BytesIO

class ClaudeVisionExtractor:
    def __init__(self, api_key: str):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.all_extracted_data = []

    def pdf_page_to_base64(self, page_image):
        """Convert PIL image to base64 for Claude API."""
        buffered = BytesIO()
        page_image.save(buffered, format="PNG")
        img_bytes = buffered.getvalue()
        return base64.standard_b64encode(img_bytes).decode('utf-8')

    def extract_from_page(self, page_image, page_num: int, total_pages: int, source_file: str):
        """Extract all solenoid data from a single PDF page using Claude Vision."""

        print(f"  Processing page {page_num}/{total_pages}...", end='', flush=True)

        # Convert image to base64
        image_base64 = self.pdf_page_to_base64(page_image)

        prompt = f"""You are analyzing page {page_num} of a technical solenoid valve catalog.

CRITICAL TASK: Extract ALL solenoid valve and coil data from this page with COMPLETE specifications.

INSTRUCTIONS:
1. Look for ALL tables on this page
2. For EACH solenoid valve/coil found, extract EVERY specification
3. If a table has capacity values for different refrigerants (R22, R134a, R404A, R407C, R502, R507, etc.) at different pressure drops (1, 2, 3, 4, 5 psi), extract ALL of them
4. Create separate column for each refrigerant + pressure combination
5. Extract temperature-based capacities if present
6. Include ALL connection types, port sizes, voltages, materials, etc.

FOR EACH PRODUCT, EXTRACT:
- Model/Part number
- Product type (valve or coil)
- Series/family
- Valve configuration (normally open/closed, manual stem yes/no)
- Connection type and size
- Port size
- Cv factor
- Pressure ratings
- ALL capacity values with refrigerant type and pressure drop
- Temperature ratings
- Voltage specifications
- Power consumption
- Materials
- Dimensions
- Any other specifications visible

Return as JSON array. Use descriptive column names like:
- "capacity_R22_1psi"
- "capacity_R134a_2psi"
- "capacity_R404A_5psi"
- "suction_capacity_40F"
- "discharge_capacity_10psi"
etc.

IMPORTANT:
- Extract EVERY value you see
- Do NOT summarize or skip data
- If same model appears multiple times with different data, keep all entries
- Use null for missing fields

Return ONLY valid JSON array, no other text."""

        try:
            response = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=16000,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/png",
                                    "data": image_base64
                                }
                            },
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ]
                    }
                ]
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
                    print(" ⚠️ No JSON found")
                    return []

            # Add source metadata
            for item in data:
                item['source_file'] = source_file
                item['source_page'] = page_num

            print(f" ✓ Extracted {len(data)} products")
            return data

        except Exception as e:
            print(f" ✗ Error: {e}")
            return []

    def process_pdf(self, pdf_path: str):
        """Process entire PDF page by page."""

        print(f"\n{'='*70}")
        print(f"CLAUDE VISION EXTRACTION")
        print(f"{'='*70}\n")
        print(f"PDF: {pdf_path}")

        # Open PDF with PyMuPDF
        print("Converting PDF pages to images...")
        try:
            doc = fitz.open(pdf_path)
            total_pages = len(doc)
            print(f"✓ Found {total_pages} pages\n")

            # Process each page
            for page_num in range(total_pages):
                page = doc[page_num]

                # Render page to image (200 DPI)
                mat = fitz.Matrix(200/72, 200/72)  # 200 DPI
                pix = page.get_pixmap(matrix=mat)

                # Convert to PIL Image
                img_data = pix.tobytes("png")
                page_image = Image.open(BytesIO(img_data))

                # Extract data from this page
                page_data = self.extract_from_page(
                    page_image,
                    page_num + 1,
                    total_pages,
                    Path(pdf_path).name
                )
                self.all_extracted_data.extend(page_data)

            doc.close()

        except Exception as e:
            print(f"Error processing PDF: {e}")
            return pd.DataFrame()

        return self.consolidate_data()

    def consolidate_data(self):
        """Consolidate data by model number - merge same models from different pages."""

        if not self.all_extracted_data:
            print("\nNo data extracted!")
            return pd.DataFrame()

        print(f"\n{'='*70}")
        print("PROCESSING EXTRACTED DATA")
        print(f"{'='*70}")
        print(f"Total entries extracted: {len(self.all_extracted_data)}")

        # Convert to DataFrame WITHOUT consolidation for now
        # (consolidation was causing data loss)
        df = pd.DataFrame(self.all_extracted_data)

        print(f"DataFrame created: {len(df)} rows, {len(df.columns)} columns")

        # Show sample of what was extracted
        if len(df) > 0:
            print(f"\nSample columns: {list(df.columns)[:10]}")
            print(f"Non-empty columns: {df.notna().sum().sum()} total values")

        return df

    def export_to_excel(self, df: pd.DataFrame, output_file: str):
        """Export to Excel with formatting."""

        if df.empty:
            print("\nNo data to export!")
            return

        print(f"\nExporting to Excel: {output_file}")

        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Solenoid_Data', index=False)

            # Auto-adjust columns
            worksheet = writer.sheets['Solenoid_Data']
            for idx, col in enumerate(df.columns):
                max_len = min(max(df[col].astype(str).apply(len).max(), len(col)) + 2, 50)
                col_letter = chr(65 + idx) if idx < 26 else chr(65 + idx//26 - 1) + chr(65 + idx%26)
                try:
                    worksheet.column_dimensions[col_letter].width = max_len
                except:
                    pass

        print(f"✓ Exported {len(df)} entries with {len(df.columns)} columns")


def main():
    # Check API key
    api_key = os.environ.get('ANTHROPIC_API_KEY')
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set")
        print("Run: export ANTHROPIC_API_KEY='your-key'")
        sys.exit(1)

    # PDF to process
    pdf_file = "catalogs/Sporlan/30-10-Solenoid-Valves.pdf"

    if not os.path.exists(pdf_file):
        print(f"ERROR: File not found: {pdf_file}")
        sys.exit(1)

    # Extract
    extractor = ClaudeVisionExtractor(api_key)
    df = extractor.process_pdf(pdf_file)

    # Export
    if not df.empty:
        output_file = "sporlan_extraction_claude_vision.xlsx"
        extractor.export_to_excel(df, output_file)

        print(f"\n{'='*70}")
        print("EXTRACTION COMPLETE!")
        print(f"{'='*70}")
        print(f"File: {output_file}")
        print(f"Total models: {len(df)}")
        print(f"Total columns: {len(df.columns)}")
        if 'model_number' in df.columns:
            print(f"Models: {sorted(df['model_number'].unique())[:20]}...")
    else:
        print("\nExtraction failed - no data retrieved")


if __name__ == "__main__":
    main()
