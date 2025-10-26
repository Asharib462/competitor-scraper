"""
Generic Solenoid Data Extractor - DeepSeek Version
This script uses DeepSeek API to intelligently extract solenoid valve and coil information
from any PDF or Word document catalog, regardless of manufacturer or format.
"""

import os
import json
from openai import OpenAI
import PyPDF2
from docx import Document
import pandas as pd
from pathlib import Path
from typing import List, Dict, Any
import sys

class SolenoidDataExtractorDeepSeek:
    def __init__(self, api_key: str = None):
        """Initialize the extractor with DeepSeek API."""
        self.api_key = api_key or os.environ.get('DEEPSEEK_API_KEY')
        if not self.api_key:
            raise ValueError("DEEPSEEK_API_KEY not found. Please set it as environment variable.")

        # Initialize OpenAI client with DeepSeek endpoint
        self.client = OpenAI(
            api_key=self.api_key,
            base_url="https://api.deepseek.com"
        )
        self.all_extracted_data = []

    def extract_text_from_pdf(self, pdf_path: str) -> str:
        """Extract text content from PDF file."""
        print(f"Extracting text from: {pdf_path}")

        text_content = ""
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                total_pages = len(pdf_reader.pages)
                print(f"  Total pages: {total_pages}")

                for page_num, page in enumerate(pdf_reader.pages, 1):
                    if page_num % 10 == 0:
                        print(f"  Processing page {page_num}/{total_pages}...")
                    text_content += f"\n\n--- PAGE {page_num} ---\n\n"
                    text_content += page.extract_text()

                print(f"  Text extraction complete ({len(text_content)} characters)")
        except Exception as e:
            print(f"Error extracting text from {pdf_path}: {e}")
            return ""

        return text_content

    def extract_text_from_docx(self, docx_path: str) -> str:
        """Extract text content from Word document (.docx) file."""
        print(f"Extracting text from Word document: {docx_path}")

        text_content = ""
        try:
            doc = Document(docx_path)
            total_paragraphs = len(doc.paragraphs)
            print(f"  Total paragraphs: {total_paragraphs}")

            for para_num, paragraph in enumerate(doc.paragraphs, 1):
                if paragraph.text.strip():
                    text_content += paragraph.text + "\n"

            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        text_content += " | ".join(row_text) + "\n"

            print(f"  Text extraction complete ({len(text_content)} characters)")
        except Exception as e:
            print(f"Error extracting text from {docx_path}: {e}")
            return ""

        return text_content

    def extract_solenoid_data_with_deepseek(self, pdf_text: str, pdf_name: str) -> List[Dict[str, Any]]:
        """Use DeepSeek API to extract solenoid valve and coil information from PDF text."""

        print(f"\nAnalyzing {pdf_name} with DeepSeek API...")
        print("This may take a moment for large documents...")

        # Chunk the text if it's too large (DeepSeek needs smaller chunks)
        max_chars = 50000  # Smaller chunks for DeepSeek

        extracted_products = []

        if len(pdf_text) > max_chars:
            # Process in chunks
            chunks = [pdf_text[i:i+max_chars] for i in range(0, len(pdf_text), max_chars)]
            print(f"  Document split into {len(chunks)} chunks for processing")

            for idx, chunk in enumerate(chunks, 1):
                print(f"  Processing chunk {idx}/{len(chunks)}...")
                chunk_products = self._process_chunk_with_deepseek(chunk, pdf_name, idx)
                extracted_products.extend(chunk_products)
        else:
            extracted_products = self._process_chunk_with_deepseek(pdf_text, pdf_name, 1)

        print(f"  Extracted {len(extracted_products)} solenoid products from {pdf_name}")
        return extracted_products

    def _process_chunk_with_deepseek(self, text_chunk: str, pdf_name: str, chunk_num: int) -> List[Dict[str, Any]]:
        """Process a single chunk of text with DeepSeek API."""

        prompt = f"""You are analyzing a technical catalog PDF for solenoid valves and solenoid coils.

PDF Source: {pdf_name} (Chunk {chunk_num})

Your task is to extract ALL information related to:
1. Solenoid valves (any type - refrigeration, hydraulic, pneumatic, etc.)
2. Solenoid coils
3. Their specifications, operating parameters, and technical details

For each solenoid product you find, extract:
- Product/Model Number
- Series/Family
- Type (valve or coil)
- Application (refrigeration, hydraulic, etc.)
- Connection Type (if applicable)
- Port Sizes (inlet/outlet if valve)
- Cv Factor (if valve)
- Pressure Ratings (MOPD, MWP, etc.)
- Voltage/Electrical Specs (if coil or valve with coil)
- Compatible Refrigerants (if refrigeration valve)
- Capacity Ratings
- Temperature Range
- Materials
- Dimensions
- Any other relevant specifications

Return the data as a JSON array of objects. Each object should have these fields (use null for missing data):
{{
  "source_pdf": "{pdf_name}",
  "product_type": "valve" or "coil",
  "model_number": "...",
  "series": "...",
  "application": "...",
  "connection_type": "...",
  "port_size_inlet": "...",
  "port_size_outlet": "...",
  "cv_factor": "...",
  "mopd": "...",
  "pressure_rating": "...",
  "voltage": "...",
  "power_consumption": "...",
  "refrigerants": "...",
  "capacity": "...",
  "temperature_range": "...",
  "material": "...",
  "dimensions": "...",
  "additional_specs": "..."
}}

IMPORTANT:
- Return ONLY the JSON array, no other text
- If no solenoid products are found in this section, return an empty array: []
- Extract as much detail as possible
- Keep specifications with their units

PDF Content:
{text_chunk}
"""

        try:
            print(f"    Sending {len(text_chunk)} characters to DeepSeek API...")
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "You are a technical data extraction expert specializing in industrial catalogs."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # Lower temperature for more consistent extraction
                max_tokens=8000,
                timeout=120  # 2 minute timeout per chunk
            )
            print(f"    ✓ Received response from DeepSeek")

            # Parse the response
            response_text = response.choices[0].message.content.strip()

            # Extract JSON from response (handle cases where DeepSeek adds explanation)
            if response_text.startswith('['):
                json_data = json.loads(response_text)
            else:
                # Try to find JSON array in the response
                import re
                json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
                if json_match:
                    json_data = json.loads(json_match.group())
                else:
                    print(f"    Warning: No JSON found in response for chunk {chunk_num}")
                    return []

            return json_data

        except json.JSONDecodeError as e:
            print(f"    Error parsing JSON from DeepSeek response: {e}")
            print(f"    Response preview: {response_text[:200]}...")
            return []
        except Exception as e:
            print(f"    Error calling DeepSeek API: {e}")
            return []

    def process_document(self, doc_path: str) -> List[Dict[str, Any]]:
        """Process a single document (PDF or DOCX) and extract solenoid data."""
        doc_name = Path(doc_path).name
        file_extension = Path(doc_path).suffix.lower()

        # Extract text based on file type
        if file_extension == '.pdf':
            doc_text = self.extract_text_from_pdf(doc_path)
        elif file_extension in ['.docx', '.doc']:
            doc_text = self.extract_text_from_docx(doc_path)
        else:
            print(f"Unsupported file format: {file_extension}")
            return []

        if not doc_text:
            print(f"No text extracted from {doc_name}, skipping...")
            return []

        # Use DeepSeek to extract solenoid data
        extracted_data = self.extract_solenoid_data_with_deepseek(doc_text, doc_name)

        return extracted_data

    # Keep backwards compatibility
    def process_pdf(self, pdf_path: str) -> List[Dict[str, Any]]:
        """Process a single PDF and extract solenoid data (legacy method)."""
        return self.process_document(pdf_path)

    def process_multiple_documents(self, doc_paths: List[str]) -> pd.DataFrame:
        """Process multiple documents (PDFs and DOCX) and combine results."""

        print(f"\n{'='*60}")
        print(f"Processing {len(doc_paths)} document(s) with DeepSeek")
        print(f"{'='*60}\n")

        for doc_path in doc_paths:
            if not os.path.exists(doc_path):
                print(f"Warning: {doc_path} not found, skipping...")
                continue

            extracted_data = self.process_document(doc_path)
            self.all_extracted_data.extend(extracted_data)

        # Convert to DataFrame
        if self.all_extracted_data:
            df = pd.DataFrame(self.all_extracted_data)
            print(f"\n{'='*60}")
            print(f"Total solenoid products extracted: {len(df)}")
            print(f"{'='*60}")
            return df
        else:
            print("\nNo data extracted from any document.")
            return pd.DataFrame()

    # Keep backwards compatibility
    def process_multiple_pdfs(self, pdf_paths: List[str]) -> pd.DataFrame:
        """Process multiple PDFs and combine results (legacy method)."""
        return self.process_multiple_documents(pdf_paths)

    def export_to_excel(self, df: pd.DataFrame, output_file: str):
        """Export extracted data to Excel file."""
        if df.empty:
            print("No data to export.")
            return

        print(f"\nExporting data to: {output_file}")

        # Create Excel writer with formatting
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Solenoid Products', index=False)

            # Auto-adjust column widths
            worksheet = writer.sheets['Solenoid Products']
            for idx, col in enumerate(df.columns):
                max_length = max(
                    df[col].astype(str).apply(len).max(),
                    len(col)
                ) + 2
                worksheet.column_dimensions[chr(65 + idx)].width = min(max_length, 50)

        print(f"Export complete! File saved: {output_file}")
        print(f"\nSummary:")
        print(f"  Total products: {len(df)}")
        if 'product_type' in df.columns:
            print(f"  Product types: {df['product_type'].value_counts().to_dict()}")
        if 'source_pdf' in df.columns:
            print(f"  Sources: {df['source_pdf'].value_counts().to_dict()}")


def main():
    """Main function to run the extractor."""

    # Check for API key
    if not os.environ.get('DEEPSEEK_API_KEY'):
        print("ERROR: DEEPSEEK_API_KEY environment variable not set.")
        print("Please set it with: export DEEPSEEK_API_KEY='your-api-key'")
        sys.exit(1)

    # Initialize extractor
    extractor = SolenoidDataExtractorDeepSeek()

    # Documents to process (supports both PDF and DOCX)
    documents = [
        "catalogs/datasheet3.docx"
    ]

    # You can add more documents here:
    # documents.append("catalogs/parker/Catalog-D-1-Reg-Sol-and-3-Way-Heat-Reclaim-Valves.pdf")
    # documents.append("catalogs/other_manufacturer/catalog.docx")

    # Process documents
    df = extractor.process_multiple_documents(documents)

    # Export to Excel
    if not df.empty:
        extractor.export_to_excel(df, "solenoid_products_extracted_deepseek.xlsx")
    else:
        print("\nNo solenoid products were extracted.")


if __name__ == "__main__":
    main()
