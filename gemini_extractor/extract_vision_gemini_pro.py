"""
Gemini 2.5 Pro Vision-Based PDF Extractor
Uses Google's Gemini 2.5 Pro API to read PDF pages as images and extract complete table data.
Pro model for higher quality extraction (vs Flash model).
"""

import os
import sys
import json
import google.generativeai as genai
import pandas as pd
import fitz  # PyMuPDF
from PIL import Image
from pathlib import Path
from io import BytesIO

class GeminiProVisionExtractor:
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        # Use gemini-2.5-pro for highest quality image analysis with vision support
        self.model = genai.GenerativeModel('gemini-2.5-pro')
        self.all_extracted_data = []

    def extract_page_text_ocr(self, page):
        """Extract text from PDF page using PyMuPDF OCR."""
        try:
            text = page.get_text("text")
            # Clean up text - remove excessive whitespace
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            return '\n'.join(lines)
        except Exception as e:
            return f"OCR failed: {e}"

    def get_page_context(self, page_image, page_ocr_text: str, page_num: int):
        """Generate a detailed summary of the page structure, content, and relationships."""

        context_prompt = f"""Analyze page {page_num} of this technical solenoid valve catalog in detail.

📄 OCR TEXT EXTRACTED FROM PAGE:
{page_ocr_text}

Now analyze the IMAGE along with the OCR text above:

Provide a comprehensive summary covering:

📍 PAGE LAYOUT & STRUCTURE:
- What is the primary purpose of this page? (product specs, coils, valves, intro, index, etc.)
- Describe the table structure(s): How many tables? How are they organized?
- Where are different product types located? (top section, bottom section, left/right columns)

🔧 PRODUCT IDENTIFICATION:
- What product types are present? (valves, coils, accessories, service kits, etc.)
- How can you distinguish between valve rows and coil rows in the tables?
- Which columns contain model numbers/product IDs?
- Are there any rows WITHOUT product IDs? (header rows, rating rows, note rows)

📊 SHARED SPECIFICATIONS:
- Are there shared ratings/specs that apply to multiple products? (voltage, pressure, temperature)
- How do you know which specs belong to which product?
- Are ratings given once for a group of products, or per product?

🔗 INTER-PAGE RELATIONSHIPS:
- Does this page reference other pages? ("continued on page X", "see page Y")
- Is this a continuation of a table from a previous page?
- Are there notes that affect how to interpret the data?

⚠️ CRITICAL DISTINCTIONS:
- How to avoid mixing valve and coil data?
- How to identify which specifications belong to valves vs coils when they share a table?
- What indicates a row should NOT be extracted? (subtotals, headers, notes)

Return a detailed summary (5-10 sentences) that will help accurately extract data.
Return ONLY the summary text, no JSON."""

        try:
            response = self.model.generate_content([context_prompt, page_image])
            return response.text.strip()
        except Exception as e:
            return f"Unable to generate context: {e}"

    def extract_from_page(self, page_image, page_num: int, total_pages: int, source_file: str, pdf_page=None):
        """Extract all solenoid data from a single PDF page using three-pass approach: OCR + Context + Extraction."""

        print(f"  Processing page {page_num}/{total_pages}...", end='', flush=True)

        # PASS 1: OCR - Extract text from PDF
        page_ocr_text = ""
        if pdf_page:
            page_ocr_text = self.extract_page_text_ocr(pdf_page)
            print(f"\n    [OCR: {len(page_ocr_text)} chars]", end='', flush=True)

        # PASS 2: Get detailed page context/summary using image + OCR
        page_context = self.get_page_context(page_image, page_ocr_text, page_num)
        print(f"\n    [Context: {len(page_context)} chars]", end='', flush=True)

        # PASS 3: Extract data using image + OCR + context
        prompt = f"""You are analyzing page {page_num} of a technical solenoid valve catalog.

📄 OCR TEXT FROM PAGE:
{page_ocr_text}

📋 PAGE CONTEXT (structure and guidance):
{page_context}

Now use the IMAGE, OCR TEXT, and CONTEXT above to extract the data accurately.

CRITICAL TASK: Extract ALL solenoid valve and coil data from this page with COMPLETE specifications.

⚠️ CHARACTER ACCURACY IS CRITICAL:
Pay EXTREME attention to similar-looking characters:
- DO NOT confuse: 4 with 9, p with f, P with F, 0 with O, 5 with S, 1 with I or l, 8 with B
- Double-check ALL model numbers and alphanumeric codes
- Preserve exact case sensitivity (A3P1 is different from A3p1)
- Verify numbers carefully (240 is NOT 249, 115 is NOT 145)

📏 UNITS IN COLUMN NAMES (CRITICAL):
- READ the units from the actual table headers or cells
- Use EXACTLY the units shown in the source data - do NOT convert or assume
- Format: "column_name (unit)" - unit in parentheses
- Examples based on what you see in the table:
  * If table shows "Voltage: 24V" → use "voltage (V)"
  * If table shows "Power: 15W" → use "power (W)"
  * If table shows "Connection Size: 3/8 in" → use "connection_size (in)"
  * If table shows "Pressure: 350 psi" → use "pressure (psi)"
  * If table shows "Capacity: 5 tons" → use "capacity (tons)"
  * If table shows "Kv: 2.5 m³/h" → use "kv_value (m³/h)"
  * If table shows "Frequency: 60 Hz" → use "frequency (Hz)"
- If NO unit is visible in the table, do NOT add a unit to the column name
- Do NOT convert units (e.g., if source shows "in", keep "in", don't change to "mm")

🔧 REQUIRED COLUMNS FOR VALVES (extract if present in data):
- "model_number" - exact model/part number as shown
- "product_type" - "valve"
- "series" - valve series/family
- "connection_type" - connection method (flare, solder, NPT, ODF, SAE, etc.)
- "connection_size (unit)" - use unit from table
- "inlet_size (unit)" - use unit from table
- "outlet_size (unit)" - use unit from table
- "inlet_connection_type" - if different from main
- "outlet_connection_type" - if different from main
- "kv_value (unit)" - use unit from table (typically m³/h)
- "cv_value (unit)" - use unit from table (typically GPM)
- "max_operating_pressure (unit)" or "MOP (unit)" or "MOPD (unit)" - use unit from table
- "medium_temperature (unit)" - use unit from table (°F or °C)
- "valve_configuration" - normally open/closed, manual stem yes/no

⚡ REQUIRED COLUMNS FOR COILS (extract if present in data):
- "model_number" - exact coil model number
- "product_type" - "coil"
- "voltage (unit)" - use unit from table (V, VAC, VDC, etc.)
- "voltage_type" - AC or DC
- "frequency (unit)" - use unit from table (Hz)
- "power (unit)" - use unit from table (W, watts, VA, etc.)
- "coil_compatibility" - which valve models it fits

📊 EXTRACT ALL OTHER SPECIFICATIONS (not limited to required columns):
Extract ANY additional data you see in the table:
- ALL capacity values with refrigerant and pressure drop
- Temperature-based capacities
- Materials (body, seal, spring, diaphragm, etc.)
- Dimensions (length, width, height, weight, orifice size, etc.)
- Pressure specifications (max differential, cracking pressure, rated pressure, etc.)
- Temperature ranges (ambient, fluid min/max, etc.)
- Flow specifications (max/min flow rates, etc.)
- Certifications, approvals, standards
- Part numbers (service kits, replacement parts, accessories, etc.)
- Installation specs (mounting, torque, etc.)
- ANY other specification visible

COLUMN NAMING RULES:
1. Use lowercase with underscores: "model_number", "connection_type"
2. Include units from table in parentheses: "voltage (V)", "pressure (psi)"
3. For refrigerant capacities: "capacity_R22_1psi (unit from table)"
4. For temperature-based: "suction_capacity_40F (unit from table)"
5. If no unit shown in table, don't add one: "model_number" NOT "model_number (text)"

EXTRACTION RULES:
✓ Extract EVERY value visible - do NOT skip anything
✓ Extract BOTH required columns AND all additional specs found in data
✓ Do NOT summarize or consolidate
✓ If same model appears multiple times with different data, keep ALL entries
✓ Use null for missing fields
✓ Use EXACT units from the source table - no conversions
✓ Verify character accuracy (4≠9, p≠f, case matters)
✓ Preserve exact model number spelling and capitalization

🚨 CRITICAL: USE OCR TEXT + CONTEXT + IMAGE TOGETHER:
✓ Use OCR text for EXACT character values (model numbers, specs) - it's more accurate than reading from image
✓ Use IMAGE for understanding table structure and spatial relationships
✓ Use CONTEXT to distinguish valve vs coil data and avoid mixing them
✓ ONLY extract rows that have a model_number/product ID in the OCR text
✓ SKIP rows without product IDs (headers, notes, subtotals, rating rows)
✓ If context mentions shared specs, replicate them for each product as needed
✓ Follow the context's guidance on which data belongs to valves vs coils
✓ If a row has no model number in OCR text, do NOT extract it as a product

Return ONLY valid JSON array, no other text."""

        # Retry logic - try up to 3 times
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Generate response with image
                response = self.model.generate_content([prompt, page_image])
                response_text = response.text.strip()

                # Parse JSON with multiple fallback strategies
                import re
                data = None

                if response_text.startswith('['):
                    data = json.loads(response_text)
                elif response_text.startswith('```json'):
                    # Remove markdown code block
                    json_text = response_text.replace('```json', '').replace('```', '').strip()
                    data = json.loads(json_text)
                else:
                    # Try to find JSON array in response
                    json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
                    if json_match:
                        data = json.loads(json_match.group())

                if data:
                    # Add source metadata
                    for item in data:
                        item['source_file'] = source_file
                        item['source_page'] = page_num

                    print(f" ✓ Extracted {len(data)} products")
                    return data
                else:
                    if attempt < max_retries - 1:
                        print(f" ⚠️ No JSON found, retrying ({attempt + 1}/{max_retries})...", end='', flush=True)
                        import time
                        time.sleep(2)
                        continue
                    else:
                        print(" ✗ No JSON found after retries")
                        return []

            except json.JSONDecodeError as e:
                if attempt < max_retries - 1:
                    print(f" ⚠️ JSON Error, retrying ({attempt + 1}/{max_retries})...", end='', flush=True)
                    import time
                    time.sleep(2)
                    continue
                else:
                    # Last attempt - try to extract partial data by fixing common JSON errors
                    try:
                        # Try to fix unterminated strings by truncating
                        import re
                        fixed_text = response_text[:response_text.rfind('}') + 1] + ']'
                        data = json.loads(fixed_text)

                        for item in data:
                            item['source_file'] = source_file
                            item['source_page'] = page_num

                        print(f" ⚠️ Partial extraction: {len(data)} products (JSON was corrupted)")
                        return data
                    except:
                        print(f" ✗ JSON Error: {e} (failed after {max_retries} retries)")
                        return []

            except Exception as e:
                if attempt < max_retries - 1:
                    print(f" ⚠️ Error, retrying ({attempt + 1}/{max_retries})...", end='', flush=True)
                    import time
                    time.sleep(3)  # Longer delay for API errors
                    continue
                else:
                    print(f" ✗ Error: {e} (failed after {max_retries} retries)")
                    return []

        return []

    def process_pdf(self, pdf_path: str):
        """Process entire PDF page by page."""

        print(f"\n{'='*70}")
        print(f"GEMINI 2.5 PRO VISION EXTRACTION")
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

                # Extract data from this page with OCR + Context + Extraction
                page_data = self.extract_from_page(
                    page_image,
                    page_num + 1,
                    total_pages,
                    Path(pdf_path).name,
                    pdf_page=page  # Pass PDF page for OCR
                )
                self.all_extracted_data.extend(page_data)

            doc.close()

        except Exception as e:
            print(f"Error processing PDF: {e}")
            return pd.DataFrame()

        return self.process_data()

    def process_data(self):
        """Process extracted data without consolidation."""

        if not self.all_extracted_data:
            print("\nNo data extracted!")
            return pd.DataFrame()

        print(f"\n{'='*70}")
        print("PROCESSING EXTRACTED DATA")
        print(f"{'='*70}")
        print(f"Total entries extracted: {len(self.all_extracted_data)}")

        # Convert to DataFrame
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
            from openpyxl.utils import get_column_letter
            worksheet = writer.sheets['Solenoid_Data']
            for idx, col in enumerate(df.columns):
                try:
                    max_len = df[col].astype(str).apply(len).max()
                    if pd.isna(max_len):
                        max_len = len(col)
                    max_len = min(max(max_len, len(col)) + 2, 50)
                    col_letter = get_column_letter(idx + 1)
                    worksheet.column_dimensions[col_letter].width = max_len
                except Exception as e:
                    pass

        print(f"✓ Exported {len(df)} entries with {len(df.columns)} columns")


def main():
    # Check API key
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        print("ERROR: GEMINI_API_KEY not set")
        print("Run: export GEMINI_API_KEY='your-key'")
        sys.exit(1)

    # PDF to process
    pdf_file = "../catalogs/Sporlan/30-10-Solenoid-Valves.pdf"

    if not os.path.exists(pdf_file):
        print(f"ERROR: File not found: {pdf_file}")
        sys.exit(1)

    # Extract
    extractor = GeminiProVisionExtractor(api_key)
    df = extractor.process_pdf(pdf_file)

    # Export
    if not df.empty:
        # Create processed_data folder if it doesn't exist
        output_dir = "../processed_data"
        os.makedirs(output_dir, exist_ok=True)

        output_file = os.path.join(output_dir, "sporlan_extraction_gemini_pro_vision_ocr_context.xlsx")
        extractor.export_to_excel(df, output_file)

        print(f"\n{'='*70}")
        print("EXTRACTION COMPLETE!")
        print(f"{'='*70}")
        print(f"File: {output_file}")
        print(f"Total entries: {len(df)}")
        print(f"Total columns: {len(df.columns)}")
        if 'model_number' in df.columns:
            print(f"Models: {sorted(df['model_number'].unique())[:20]}...")
    else:
        print("\nExtraction failed - no data retrieved")


if __name__ == "__main__":
    main()
