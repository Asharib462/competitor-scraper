"""
Test script to verify table extraction works for Parker G7 SERIES Solenoid Valves
"""
import os
import re
import time
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from urllib.parse import urljoin


def extract_products_from_tables(html, base_url):
    """
    Extract product links from tables (enhanced version).
    """
    soup = BeautifulSoup(html, 'html.parser')
    product_urls = []

    # Find all tables
    tables = soup.find_all('table')
    print(f"  → Found {len(tables)} table(s)")

    for table_idx, table in enumerate(tables, 1):
        print(f"\n  Table {table_idx}:")
        # Find all links in the table
        links = table.find_all('a', href=True)
        print(f"    → Found {len(links)} links in table")

        for link in links:
            href = link['href']
            href_lower = href.lower()
            link_text = link.get_text().strip()

            # Skip obvious non-product links
            skip_patterns = [
                '/product-list', '/products/', '/category', '/categories',
                '/search', '/filter', '/compare', 'javascript:', '#',
                '/blog', '/news', '/about', '/contact', '/support',
                '/login', '/register', '/account', '/cart', '/checkout'
            ]
            if any(skip in href_lower for skip in skip_patterns):
                continue

            # Positive patterns - be VERY inclusive for product links
            is_product = (
                # Standard product URL patterns
                any(ind in href_lower for ind in ['/product/', '/p/', '/item/', '-p-']) or
                # Contains model/part number patterns (alphanumeric with dashes/underscores)
                bool(re.search(r'/[A-Z0-9]+-[A-Z0-9]+', href, re.I)) or
                bool(re.search(r'/[A-Z]{2,}\d+', href, re.I)) or
                # Link text looks like a model number
                bool(re.match(r'^[A-Z]{2,}\d+[A-Z0-9]*$', link_text, re.I))
            )

            if is_product:
                # Make absolute URL
                if href.startswith('http'):
                    url = href
                else:
                    url = urljoin(base_url, href)

                product_urls.append({
                    'url': url,
                    'text': link_text,
                    'href': href
                })
                print(f"    ✓ Product: {link_text} → {href[:60]}")

    return product_urls


def test_g7_series():
    """Test extraction of G7 SERIES Solenoid Valves."""
    print("="*70)
    print("PARKER G7 SERIES TABLE EXTRACTION TEST")
    print("="*70)

    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    page = browser.new_page()
    page.set_viewport_size({"width": 1280, "height": 720})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    })

    try:
        # Navigate to Parker
        print("\n🌐 Navigating to parker.com...")
        page.goto("https://www.parker.com", wait_until="load", timeout=30000)
        time.sleep(3)

        # Search for G7 SERIES Solenoid Valves
        print("\n🔍 Searching for 'G7 SERIES Solenoid Valves'...")
        search_input = page.locator('input[type="search"], input[name="q"], input[placeholder*="search" i]').first
        search_input.fill("G7 SERIES Solenoid Valves")
        search_input.press("Enter")

        print("  → Waiting for search results...")
        time.sleep(5)

        # Get all links from search results
        print("\n📄 Looking for first result...")
        html_content = page.content()
        soup = BeautifulSoup(html_content, 'html.parser')

        # Find first product/category result
        # Try multiple patterns for search results
        first_result = None
        for selector in ['.search-result a', '.product-item a', 'a[href*="product"]', 'a[href*="series"]']:
            links = soup.select(selector)
            if links:
                for link in links[:5]:  # Check first 5 links
                    href = link.get('href', '')
                    text = link.get_text().strip()
                    if 'g7' in text.lower() or 'g7' in href.lower():
                        first_result = href
                        print(f"  ✓ Found: {text}")
                        print(f"    URL: {href}")
                        break
                if first_result:
                    break

        if not first_result:
            print("  ✗ Could not find G7 result, showing all links:")
            all_links = soup.find_all('a', href=True)[:20]
            for link in all_links:
                print(f"    - {link.get_text().strip()[:50]} → {link['href'][:60]}")
            return

        # Navigate to the product page
        if first_result.startswith('http'):
            product_url = first_result
        else:
            product_url = urljoin('https://www.parker.com', first_result)

        print(f"\n🌐 Navigating to product page...")
        print(f"  URL: {product_url}")
        page.goto(product_url, wait_until="load", timeout=30000)
        time.sleep(5)

        # Extract products from tables
        print("\n📊 Extracting products from tables...")
        html_content = page.content()
        products = extract_products_from_tables(html_content, product_url)

        # Show summary
        print("\n" + "="*70)
        print(f"✓ FOUND {len(products)} PRODUCTS IN TABLES")
        print("="*70)

        if products:
            print("\nFirst 10 products:")
            for i, product in enumerate(products[:10], 1):
                print(f"  [{i}] {product['text']}")
                print(f"      → {product['url']}")
        else:
            print("\n⚠ No products found in tables!")
            print("Let me show you what tables are on the page:")
            soup = BeautifulSoup(html_content, 'html.parser')
            tables = soup.find_all('table')
            print(f"  → Found {len(tables)} table(s) total")
            for idx, table in enumerate(tables[:3], 1):
                print(f"\n  Table {idx} preview:")
                rows = table.find_all('tr')[:3]
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    print(f"    {' | '.join([c.get_text().strip()[:30] for c in cells])}")

    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()

    finally:
        print("\n🔍 Press Enter to close browser...")
        input()
        page.close()
        browser.close()
        playwright.stop()


if __name__ == "__main__":
    test_g7_series()
