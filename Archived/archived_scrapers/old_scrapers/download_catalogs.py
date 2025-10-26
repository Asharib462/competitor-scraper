"""
Download PDF Catalogs via Google Search
Searches for competitor product catalogs and downloads PDFs
"""
import os
import requests
from pathlib import Path
from datetime import datetime
import time


def search_and_download_catalogs(company, product_category, max_pdfs=3, output_dir="catalogs"):
    """
    Search Google for PDF catalogs and download them

    Args:
        company: Company name (e.g., "Parker")
        product_category: Product category (e.g., "Refrigeration Solenoid Valves")
        max_pdfs: Maximum number of PDFs to download
        output_dir: Directory to save PDFs
    """
    # Create output directory
    output_path = Path(output_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_dir = output_path / f"{company}_{product_category.replace(' ', '_')}_{timestamp}"
    session_dir.mkdir(parents=True, exist_ok=True)

    print("="*70)
    print(f"CATALOG PDF DOWNLOADER")
    print(f"Company: {company}")
    print(f"Category: {product_category}")
    print(f"Max PDFs: {max_pdfs}")
    print("="*70)
    print()

    # Construct search query
    search_query = f"{company} {product_category} catalog PDF"
    print(f"🔍 Search query: {search_query}")
    print()

    # Use Google Custom Search (we'll need to do manual search for now)
    # For now, let's use a simpler approach with common catalog URL patterns

    # Common Parker catalog URLs
    catalog_urls = [
        # Sporlan division catalogs
        "https://ph.parker.com/content/dam/Parker-com/Literature/Sporlan-Division/Catalogs/Sporlan_catalog.pdf",
        "https://www.parker.com/Literature/Sporlan%20Division/Catalogs/Sporlan-Catalog-100-10.pdf",
        "https://www.parker.com/Literature/Sporlan-Division/Catalogs/Sporlan-Catalog.pdf",
        # General refrigeration catalogs
        "https://www.parker.com/content/dam/Parker-com/Literature/Sporlan-Division/Bulletins/Sporlan-Solenoid-Valves.pdf",
        "https://ph.parker.com/us/en/divisions/sporlan-division/literature",
    ]

    print(f"📥 Attempting to download catalogs...")
    print()

    downloaded = 0

    for i, url in enumerate(catalog_urls, 1):
        if downloaded >= max_pdfs:
            break

        print(f"[{i}] Trying: {url[:80]}...")

        try:
            response = requests.get(url, timeout=30, headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            })

            if response.status_code == 200:
                # Check if it's actually a PDF
                content_type = response.headers.get('Content-Type', '').lower()

                if 'pdf' in content_type or url.endswith('.pdf'):
                    # Save PDF
                    filename = f"catalog_{downloaded + 1}_{url.split('/')[-1]}"
                    if not filename.endswith('.pdf'):
                        filename += '.pdf'

                    pdf_path = session_dir / filename
                    pdf_path.write_bytes(response.content)

                    size_mb = len(response.content) / (1024 * 1024)
                    print(f"  ✓ Downloaded: {filename} ({size_mb:.2f} MB)")
                    downloaded += 1
                else:
                    print(f"  ✗ Not a PDF (Content-Type: {content_type})")
            else:
                print(f"  ✗ HTTP {response.status_code}")

        except Exception as e:
            print(f"  ✗ Error: {str(e)[:60]}")

        print()
        time.sleep(1)  # Be polite

    print("="*70)
    print(f"✓ Downloaded {downloaded} catalog(s)")
    print(f"📁 Saved to: {session_dir}")
    print("="*70)

    return session_dir


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Download competitor product catalogs')
    parser.add_argument('--company', default='Parker', help='Company name')
    parser.add_argument('--category', default='Refrigeration Solenoid Valves', help='Product category')
    parser.add_argument('--max-pdfs', type=int, default=3, help='Maximum PDFs to download')

    args = parser.parse_args()

    search_and_download_catalogs(
        company=args.company,
        product_category=args.category,
        max_pdfs=args.max_pdfs
    )
