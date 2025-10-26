"""
Generic JSON Preprocessing Script with Gemini AI
Similar to PDF processing, but for product JSON data

Processes JSONs from harvested_data and extracts structured information using LLM
"""
import os
import json
import google.generativeai as genai
from pathlib import Path
import argparse
from typing import List, Dict

# Configure Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


class JSONProcessor:
    """Process product JSONs with Gemini LLM"""

    def __init__(self, model_name="gemini-2.0-flash-exp"):
        """
        Initialize JSON processor

        Args:
            model_name: Gemini model to use (flash for speed, pro for quality)
        """
        self.model_name = model_name
        if GEMINI_API_KEY:
            self.model = genai.GenerativeModel(model_name)
        else:
            print("⚠️  GEMINI_API_KEY not set. Running in dry-run mode.")
            self.model = None

    def load_jsons_from_version(self, version: str, limit: int = None) -> List[Dict]:
        """
        Load JSON files from a specific version

        Args:
            version: Version folder (e.g., 'v28', 'v24')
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
                'cad_files': json_data.get('props', {}).get('pageProps', {}).get('caddata', []),
                'documents': json_data.get('props', {}).get('pageProps', {}).get('assetdata', {}),
            }
        except Exception as e:
            print(f"  ✗ Error extracting product info: {str(e)}")
            return {}

    def process_with_llm(self, product_info: Dict, custom_prompt: str = None) -> str:
        """
        Process product information with Gemini LLM

        Args:
            product_info: Extracted product information
            custom_prompt: Optional custom prompt (uses default if None)

        Returns:
            LLM response text
        """
        if not self.model:
            return "[DRY RUN] Would process with LLM"

        # Default prompt for competitive analysis
        if not custom_prompt:
            custom_prompt = """
            Analyze this competitor product data and extract:
            1. Key specifications and features
            2. Target applications/use cases
            3. Competitive advantages (if mentioned)
            4. Technical capabilities
            5. Any unique selling points

            Provide a structured analysis.
            """

        # Prepare product data as text
        product_text = f"""
        Product: {product_info.get('part_number')} - {product_info.get('name')}

        Description: {product_info.get('short_description')}

        Information: {product_info.get('information')}

        Technical Specifications:
        - Body Material: {product_info.get('body_material')}
        - Connection Size: {product_info.get('connection_size')}
        - Orifice Size: {product_info.get('orifice_size')}
        - Product Type: {product_info.get('product_type')}

        Price: {product_info.get('price') or 'Not available'}
        URL: {product_info.get('product_url')}
        """

        try:
            response = self.model.generate_content(custom_prompt + "\n\n" + product_text)
            return response.text
        except Exception as e:
            return f"✗ LLM Error: {str(e)}"

    def process_version(self, version: str, limit: int = None, output_file: str = None, custom_prompt: str = None):
        """
        Process all JSONs from a version

        Args:
            version: Version folder (e.g., 'v28', 'v24')
            limit: Max JSONs to process (None = all)
            output_file: Where to save results (None = print to console)
            custom_prompt: Custom LLM prompt
        """
        print(f"\n{'='*70}")
        print(f"Processing {version}")
        print(f"{'='*70}\n")

        # Load JSONs
        print(f"📂 Loading JSONs from {version}...")
        json_data_list = self.load_jsons_from_version(version, limit)
        print(f"✓ Loaded {len(json_data_list)} JSON files\n")

        results = []

        for idx, (filepath, json_data) in enumerate(json_data_list, 1):
            print(f"[{idx}/{len(json_data_list)}] Processing {filepath.name}...")

            # Extract product info
            product_info = self.extract_product_info(json_data)
            print(f"  → Part Number: {product_info.get('part_number')}")
            print(f"  → Name: {product_info.get('name')}")

            # Process with LLM
            if self.model:
                print(f"  → Analyzing with {self.model_name}...")
                llm_analysis = self.process_with_llm(product_info, custom_prompt)
                print(f"  ✓ Analysis complete\n")
            else:
                llm_analysis = "[Dry run - no LLM processing]"
                print(f"  ⊘ Skipped LLM (dry run)\n")

            results.append({
                'file': filepath.name,
                'product_info': product_info,
                'llm_analysis': llm_analysis
            })

        # Save or print results
        if output_file:
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)

            print(f"✓ Results saved to: {output_path}")
        else:
            print(f"\n{'='*70}")
            print("RESULTS")
            print(f"{'='*70}\n")
            for result in results:
                print(f"\n--- {result['file']} ---")
                print(f"Part: {result['product_info'].get('part_number')}")
                print(f"\nAnalysis:\n{result['llm_analysis']}\n")


def main():
    parser = argparse.ArgumentParser(description='Process product JSONs with Gemini LLM')
    parser.add_argument('--version', type=str, required=True, help='Version to process (e.g., v28, v24)')
    parser.add_argument('--limit', type=int, default=None, help='Max number of JSONs to process (default: all)')
    parser.add_argument('--output', type=str, default=None, help='Output file path (default: print to console)')
    parser.add_argument('--model', type=str, default='gemini-2.0-flash-exp',
                        choices=['gemini-2.0-flash-exp', 'gemini-exp-1206'],
                        help='Gemini model (default: 2.0 flash for speed)')
    parser.add_argument('--prompt', type=str, default=None, help='Custom prompt file or text')

    args = parser.parse_args()

    # Load custom prompt if provided
    custom_prompt = None
    if args.prompt:
        if Path(args.prompt).exists():
            custom_prompt = Path(args.prompt).read_text()
        else:
            custom_prompt = args.prompt

    # Create processor
    processor = JSONProcessor(model_name=args.model)

    # Process version
    processor.process_version(
        version=args.version,
        limit=args.limit,
        output_file=args.output,
        custom_prompt=custom_prompt
    )

    print("\n✓ DONE!")


if __name__ == "__main__":
    main()
