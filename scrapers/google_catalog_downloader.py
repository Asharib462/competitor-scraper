"""
Google Catalog PDF Downloader
Searches Google for competitor catalogs and downloads PDFs from results
"""
import os
import time
import requests
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright
from urllib.parse import urlparse, unquote
import argparse


def search_and_download_catalogs(company, product_category, output_dir="catalogs"):
    """
    Search Google for PDF catalogs and download them

    Args:
        company: Company name (e.g., "Parker")
        product_category: Product category (e.g., "Refrigeration Solenoid Valves")
        output_dir: Directory to save PDFs
    """
    # Create output directory (company-only folder, no timestamp)
    output_path = Path(output_dir)
    session_dir = output_path / company
    session_dir.mkdir(parents=True, exist_ok=True)

    print("="*70)
    print(f"GOOGLE CATALOG PDF DOWNLOADER")
    print(f"Company: {company}")
    print(f"Category: {product_category}")
    print("="*70)
    print()

    # Construct search query
    search_query = f"{company} {product_category} catalog PDF"
    print(f"🔍 Search query: '{search_query}'")
    print()

    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    page = browser.new_page()
    page.set_viewport_size({"width": 1280, "height": 720})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    })

    pdf_urls = []

    try:
        # Navigate to DuckDuckGo (no login required)
        duckduckgo_url = f"https://duckduckgo.com/?q={search_query.replace(' ', '+')}"
        print(f"🌐 Navigating to DuckDuckGo (no login required)...")
        page.goto(duckduckgo_url, wait_until="load", timeout=30000)
        time.sleep(5)  # Wait for results to load

        # Extract all links from search results
        print(f"📄 Extracting search results...")
        html_content = page.content()

        # Find all links (DuckDuckGo uses different selectors)
        links = page.query_selector_all('a[href]')

        print(f"  → Found {len(links)} total links")
        print()

        for link in links:
            href = link.get_attribute('href')
            if not href:
                continue

            # Check if URL points to a PDF
            if '.pdf' in href.lower():
                # Clean up DuckDuckGo redirect URL
                if '//duckduckgo.com/l/' in href:
                    # DuckDuckGo uses uddg parameter for actual URL
                    if 'uddg=' in href:
                        start = href.find('uddg=') + 5
                        end = href.find('&', start)
                        if end == -1:
                            actual_url = href[start:]
                        else:
                            actual_url = href[start:end]
                        actual_url = unquote(actual_url)
                    else:
                        continue
                else:
                    actual_url = href

                # Verify it's a valid URL
                if actual_url.startswith('http') and actual_url not in pdf_urls:
                    pdf_urls.append(actual_url)
                    print(f"  ✓ PDF #{len(pdf_urls)}: {actual_url[:80]}...")

        print()
        print(f"📊 Found {len(pdf_urls)} PDF links")
        print()

    finally:
        page.close()
        browser.close()
        playwright.stop()

    # Download PDFs
    if not pdf_urls:
        print("❌ No PDF links found in search results")
        return session_dir

    print(f"📥 Downloading all {len(pdf_urls)} PDFs...")
    print()

    downloaded = 0
    for i, pdf_url in enumerate(pdf_urls, 1):
        print(f"[{i}/{len(pdf_urls)}] Downloading: {pdf_url[:80]}...")

        try:
            response = requests.get(pdf_url, timeout=60, headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            })

            if response.status_code == 200:
                # Verify it's actually a PDF
                content_type = response.headers.get('Content-Type', '').lower()

                if 'pdf' in content_type or pdf_url.endswith('.pdf'):
                    # Generate filename
                    url_path = urlparse(pdf_url).path
                    filename = url_path.split('/')[-1]
                    if not filename or not filename.endswith('.pdf'):
                        filename = f"catalog_{i}.pdf"

                    # Save PDF
                    pdf_path = session_dir / filename
                    pdf_path.write_bytes(response.content)

                    size_mb = len(response.content) / (1024 * 1024)
                    print(f"  ✓ Saved: {filename} ({size_mb:.2f} MB)")
                    downloaded += 1
                else:
                    print(f"  ✗ Not a PDF (Content-Type: {content_type})")
            else:
                print(f"  ✗ HTTP {response.status_code}")

        except Exception as e:
            print(f"  ✗ Error: {str(e)[:60]}")

        print()
        time.sleep(2)  # Be polite

    print("="*70)
    print(f"✓ Downloaded {downloaded} catalog(s)")
    print(f"📁 Saved to: {session_dir}")
    print("="*70)

    return session_dir


def main():
    parser = argparse.ArgumentParser(description='Download competitor product catalogs via Google search')
    parser.add_argument('--company', default='Parker', help='Company name')
    parser.add_argument('--category', default='Refrigeration Solenoid Valves', help='Product category')

    args = parser.parse_args()

    search_and_download_catalogs(
        company=args.company,
        product_category=args.category
    )


if __name__ == "__main__":
    main()
