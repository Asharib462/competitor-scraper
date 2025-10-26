"""
Direct JSON to Excel Extraction - Single Step Process
Processes JSONs from latest version and generates Excel file directly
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


class DirectJSONToExcelProcessor:
    """Process JSONs directly to Excel in a single step"""

    def __init__(self, model_name="gemini-2.0-flash-exp"):
        """
        Initialize processor

        Args:
            model_name: Gemini model to use
        """
        self.model_name = model_name
        if GEMINI_API_KEY:
            self.model = genai.GenerativeModel(model_name)
        else:
            raise ValueError("GEMINI_API_KEY not set. Please set it before running.")

    def find_latest_version(self, base_dir: str = "harvested_data") -> str:
        """
        Find the latest version folder (highest vXX number)

        Args:
            base_dir: Base directory containing version folders

        Returns:
            Latest version folder name
        """
        base_path = Path(base_dir)
        version_folders = [d for d in base_path.iterdir() if d.is_dir() and d.name.startswith('v')]

        if not version_folders:
            raise ValueError(f"No version folders found in {base_dir}")

        # Sort by version number
        version_folders.sort(key=lambda x: int(x.name[1:]), reverse=True)
        latest = version_folders[0].name

        print(f"✓ Found latest version: {latest}")
        return latest

    def load_jsons_from_version(self, version: str, limit: int = None) -> List[Dict]:
        """
        Load JSON files from a specific version

        Args:
            version: Version folder (e.g., 'v28')
            limit: Maximum number of JSONs to load (None = all)

        Returns:
            List of (filepath, json_data) tuples
        """
        base_dir = Path("harvested_data") / version

        # Find the session folder
        session_folders = list(base_dir.glob("Parker_*"))
        if not session_folders:
            print(f"✗ No session folder found in {base_dir}")
            return []

        session_folder = session_folders[0]
        json_dir = session_folder / "json"

        if not json_dir.exists():
            print(f"✗ No json folder found in {session_folder}")
            return []

        # Load JSON files
        json_files = sorted(list(json_dir.glob("*.json")))
        if limit:
            json_files = json_files[:limit]

        results = []
        for json_file in json_files:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    results.append((json_file, data))
            except Exception as e:
                print(f"  ✗ Error loading {json_file.name}: {str(e)}")

        return results

    def extract_product_info(self, json_data: Dict) -> Dict:
        """
        Extract key product information from JSON

        Args:
            json_data: Raw JSON data

        Returns:
            Extracted product info
        """
        try:
            product_data = json_data.get('props', {}).get('pageProps', {}).get('productdata', {})

            return {
                'part_number': product_data.get('part-number', ''),
                'name': product_data.get('name', ''),
                'short_description': product_data.get('short-description', ''),
                'information': product_data.get('information', ''),
                'technical_specifications': product_data.get('technical-specifications', []),
                'body_material': next((spec.get('Body Material') for spec in product_data.get('technical-specifications', []) if 'Body Material' in spec), ''),
                'connection_size': next((spec.get('Connection Size') for spec in product_data.get('technical-specifications', []) if 'Connection Size' in spec), ''),
                'orifice_size': next((spec.get('Orifice Size') for spec in product_data.get('technical-specifications', []) if 'Orifice Size' in spec), ''),
                'product_type': next((spec.get('Product Type') for spec in product_data.get('technical-specifications', []) if 'Product Type' in spec), ''),
                'price': product_data.get('price'),
                'product_url': product_data.get('productURL', ''),
            }
        except Exception as e:
            print(f"  ✗ Error extracting product info: {str(e)}")
            return {}

    def extract_to_excel_row(self, product_info: Dict, filename: str) -> Dict:
        """
        Use Gemini to extract structured data for Excel

        Args:
            product_info: Extracted product information
            filename: Source JSON filename

        Returns:
            Structured data dictionary for Excel row
        """
        # Extraction prompt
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
        Product URL: {product_url}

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
            information=str(product_info.get('information', 'N/A'))[:800],  # Limit length
            body_material=product_info.get('body_material', 'N/A'),
            connection_size=product_info.get('connection_size', 'N/A'),
            orifice_size=product_info.get('orifice_size', 'N/A'),
            product_type=product_info.get('product_type', 'N/A'),
            product_url=product_info.get('product_url', 'N/A')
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
            extracted_data['source_json'] = filename
            return extracted_data

        except json.JSONDecodeError as e:
            print(f"  ✗ JSON parse error: {str(e)}")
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
                'product_url': product_info.get('product_url', 'N/A'),
                'source_json': filename
            }
        except Exception as e:
            print(f"  ✗ Extraction error: {str(e)}")
            return None

    def process_to_excel(self, version: str = None, limit: int = None, output_file: str = None):
        """
        Process JSONs from version and create Excel output

        Args:
            version: Version folder (None = auto-detect latest)
            limit: Max JSONs to process (None = all)
            output_file: Output Excel file path
        """
        # Find latest version if not specified
        if not version:
            version = self.find_latest_version()

        print(f"\n{'='*70}")
        print(f"Processing {version}")
        print(f"{'='*70}\n")

        # Load JSONs
        print(f"📂 Loading JSONs from {version}...")
        json_data_list = self.load_jsons_from_version(version, limit)
        print(f"✓ Loaded {len(json_data_list)} JSON files\n")

        all_extracted_data = []

        # Process each JSON
        for idx, (filepath, json_data) in enumerate(json_data_list, 1):
            filename = filepath.name
            print(f"[{idx}/{len(json_data_list)}] Processing {filename}...")

            # Extract product info
            product_info = self.extract_product_info(json_data)
            part_number = product_info.get('part_number', 'Unknown')
            print(f"  → Part Number: {part_number}")

            # Add delay to avoid rate limits (10 requests/min = 6 seconds between requests)
            if idx > 1:
                time.sleep(6)

            # Extract to Excel row
            extracted = self.extract_to_excel_row(product_info, filename)
            if extracted:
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
                'product_url', 'source_json'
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
            print(f"✓ Version processed: {version}")
            print(f"{'='*70}\n")
        else:
            print("\n✗ No data extracted. Excel file not created.\n")


def main():
    parser = argparse.ArgumentParser(description='Process JSONs to Excel in single step')
    parser.add_argument('--version', type=str, default=None,
                        help='Version to process (default: auto-detect latest)')
    parser.add_argument('--limit', type=int, default=None,
                        help='Max number of JSONs to process (default: all)')
    parser.add_argument('--output', type=str, required=True,
                        help='Output Excel file path')
    parser.add_argument('--model', type=str, default='gemini-2.0-flash-exp',
                        choices=['gemini-2.0-flash-exp', 'gemini-exp-1206'],
                        help='Gemini model (default: 2.0 flash)')

    args = parser.parse_args()

    # Create processor
    processor = DirectJSONToExcelProcessor(model_name=args.model)

    # Process to Excel
    processor.process_to_excel(
        version=args.version,
        limit=args.limit,
        output_file=args.output
    )

    print("✓ DONE!")


if __name__ == "__main__":
    main()
