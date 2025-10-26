"""
Extract Structured Data from JSON Analysis to Excel using Gemini
Similar to PDF extraction workflow, but for processed JSON data
"""
import os
import json
import google.generativeai as genai
from pathlib import Path
import pandas as pd
from typing import List, Dict
import argparse
import time

# Configure Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


class JSONToExcelExtractor:
    """Extract structured data from JSON analysis to Excel"""

    def __init__(self, model_name="gemini-2.0-flash-exp"):
        """
        Initialize extractor

        Args:
            model_name: Gemini model to use
        """
        self.model_name = model_name
        if GEMINI_API_KEY:
            self.model = genai.GenerativeModel(model_name)
        else:
            raise ValueError("GEMINI_API_KEY not set. Please set it before running.")

    def load_json_analysis(self, json_file: str) -> List[Dict]:
        """
        Load processed JSON analysis file

        Args:
            json_file: Path to JSON analysis file

        Returns:
            List of product analyses
        """
        with open(json_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    def extract_to_table(self, product_data: Dict) -> Dict:
        """
        Use Gemini to extract structured table data from product analysis

        Args:
            product_data: Product info and LLM analysis

        Returns:
            Structured data dictionary
        """
        product_info = product_data.get('product_info', {})
        llm_analysis = product_data.get('llm_analysis', '')

        # Extraction prompt similar to PDF processing
        prompt = """
        Extract the following information from this competitor product data and present it in a structured format.

        Extract these fields:
        1. Part Number
        2. Product Name
        3. Body Material
        4. Connection Size
        5. Orifice Size
        6. Product Type
        7. Max Pressure (PSI)
        8. Temperature Range
        9. Refrigerant Compatibility
        10. Key Features (comma-separated)
        11. Applications (comma-separated)
        12. Competitive Advantages (brief summary)
        13. Unique Selling Points (brief summary)
        14. Product URL

        Product Data:
        Part Number: {part_number}
        Name: {name}
        Description: {description}
        Information: {information}
        Body Material: {body_material}
        Connection Size: {connection_size}
        Orifice Size: {orifice_size}
        Product Type: {product_type}

        LLM Analysis:
        {llm_analysis}

        Return ONLY a valid JSON object with these exact keys:
        {{
            "part_number": "...",
            "product_name": "...",
            "body_material": "...",
            "connection_size": "...",
            "orifice_size": "...",
            "product_type": "...",
            "max_pressure_psi": "...",
            "temperature_range": "...",
            "refrigerant_compatibility": "...",
            "key_features": "...",
            "applications": "...",
            "competitive_advantages": "...",
            "unique_selling_points": "...",
            "product_url": "..."
        }}

        If any field is not available, use "N/A".
        """.format(
            part_number=product_info.get('part_number', 'N/A'),
            name=product_info.get('name', 'N/A'),
            description=product_info.get('short_description', 'N/A'),
            information=product_info.get('information', 'N/A')[:500],  # Limit length
            body_material=product_info.get('body_material', 'N/A'),
            connection_size=product_info.get('connection_size', 'N/A'),
            orifice_size=product_info.get('orifice_size', 'N/A'),
            product_type=product_info.get('product_type', 'N/A'),
            llm_analysis=llm_analysis[:1000] if llm_analysis else 'N/A'  # Limit length
        )

        # Retry logic for rate limits
        max_retries = 3
        retry_delay = 5  # seconds

        for attempt in range(max_retries):
            try:
                response = self.model.generate_content(prompt)
                result_text = response.text.strip()
                break  # Success, exit retry loop
            except Exception as e:
                if '429' in str(e) or 'quota' in str(e).lower():
                    if attempt < max_retries - 1:
                        wait_time = retry_delay * (attempt + 1)
                        print(f"  ⏳ Rate limit hit, waiting {wait_time}s...")
                        time.sleep(wait_time)
                        continue
                raise  # Re-raise if not a rate limit or max retries exceeded

        try:

            # Clean JSON response (remove markdown code blocks if present)
            if result_text.startswith('```json'):
                result_text = result_text.replace('```json', '').replace('```', '').strip()
            elif result_text.startswith('```'):
                result_text = result_text.replace('```', '').strip()

            # Parse JSON
            extracted_data = json.loads(result_text)
            return extracted_data

        except json.JSONDecodeError as e:
            print(f"  ✗ JSON parse error: {str(e)}")
            print(f"  Raw response: {response.text[:200]}")
            # Return basic data if parsing fails
            return {
                'part_number': product_info.get('part_number', 'N/A'),
                'product_name': product_info.get('name', 'N/A'),
                'body_material': product_info.get('body_material', 'N/A'),
                'connection_size': product_info.get('connection_size', 'N/A'),
                'orifice_size': product_info.get('orifice_size', 'N/A'),
                'product_type': product_info.get('product_type', 'N/A'),
                'max_pressure_psi': 'N/A',
                'temperature_range': 'N/A',
                'refrigerant_compatibility': 'N/A',
                'key_features': 'N/A',
                'applications': 'N/A',
                'competitive_advantages': 'N/A',
                'unique_selling_points': 'N/A',
                'product_url': product_info.get('product_url', 'N/A')
            }
        except Exception as e:
            print(f"  ✗ Extraction error: {str(e)}")
            return None

    def process_to_excel(self, json_files: List[str], output_file: str):
        """
        Process JSON analysis files and create Excel output

        Args:
            json_files: List of JSON analysis files to process
            output_file: Output Excel file path
        """
        all_extracted_data = []

        for json_file in json_files:
            print(f"\n{'='*70}")
            print(f"Processing: {json_file}")
            print(f"{'='*70}\n")

            # Load analysis data
            products = self.load_json_analysis(json_file)
            print(f"✓ Loaded {len(products)} products\n")

            # Extract structured data for each product
            for idx, product_data in enumerate(products, 1):
                product_info = product_data.get('product_info', {})
                part_number = product_info.get('part_number', 'Unknown')

                print(f"[{idx}/{len(products)}] Extracting: {part_number}")

                # Add delay to avoid rate limits (10 requests/min = 6 seconds between requests)
                if idx > 1:
                    time.sleep(6)

                extracted = self.extract_to_table(product_data)
                if extracted:
                    # Add source info
                    extracted['source_file'] = Path(json_file).name
                    extracted['source_json'] = product_data.get('file', '')
                    all_extracted_data.append(extracted)
                    print(f"  ✓ Extracted successfully\n")
                else:
                    print(f"  ✗ Extraction failed\n")

        # Create DataFrame
        if all_extracted_data:
            df = pd.DataFrame(all_extracted_data)

            # Reorder columns for better readability
            column_order = [
                'part_number', 'product_name', 'product_type',
                'body_material', 'connection_size', 'orifice_size',
                'max_pressure_psi', 'temperature_range', 'refrigerant_compatibility',
                'key_features', 'applications',
                'competitive_advantages', 'unique_selling_points',
                'product_url', 'source_file', 'source_json'
            ]

            # Only use columns that exist
            column_order = [col for col in column_order if col in df.columns]
            df = df[column_order]

            # Save to Excel
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            df.to_excel(output_path, index=False, engine='openpyxl')

            print(f"\n{'='*70}")
            print(f"✓ Excel file created: {output_path}")
            print(f"✓ Total products extracted: {len(all_extracted_data)}")
            print(f"{'='*70}\n")
        else:
            print("\n✗ No data extracted. Excel file not created.\n")


def main():
    parser = argparse.ArgumentParser(description='Extract JSON analysis to Excel using Gemini')
    parser.add_argument('--input', type=str, nargs='+', required=True,
                        help='Input JSON analysis files (can specify multiple)')
    parser.add_argument('--output', type=str, required=True,
                        help='Output Excel file path')
    parser.add_argument('--model', type=str, default='gemini-2.0-flash-exp',
                        choices=['gemini-2.0-flash-exp', 'gemini-exp-1206'],
                        help='Gemini model (default: 2.0 flash)')

    args = parser.parse_args()

    # Create extractor
    extractor = JSONToExcelExtractor(model_name=args.model)

    # Process to Excel
    extractor.process_to_excel(
        json_files=args.input,
        output_file=args.output
    )

    print("✓ DONE!")


if __name__ == "__main__":
    main()
