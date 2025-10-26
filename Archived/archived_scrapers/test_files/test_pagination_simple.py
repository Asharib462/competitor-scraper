"""
Simple test to count ALL products with pagination from G7 table
"""
import re
import time
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from urllib.parse import urljoin


def extract_table_products(html, base_url):
    """Extract products from tables on current page."""
    soup = BeautifulSoup(html, 'html.parser')
    products = []

    tables = soup.find_all('table')
    for table in tables:
        links = table.find_all('a', href=True)
        for link in links:
            href = link['href']
            text = link.get_text().strip()

            # Skip non-product links
            skip_patterns = [
                '/product-list', '/products/', '/category', '/categories',
                '/search', '/filter', '/compare', 'javascript:', '#',
                '/blog', '/news', '/about', '/contact', '/support',
                '/login', '/register', '/account', '/cart', '/checkout'
            ]
            if any(skip in href.lower() for skip in skip_patterns):
                continue

            # Look for product patterns
            is_product = (
                any(p in href.lower() for p in ['/product/', '/p/', '/item/']) or
                bool(re.search(r'/[A-Z0-9]+-[A-Z0-9]+', href, re.I)) or
                bool(re.search(r'/[A-Z]{2,}\d+', href, re.I)) or
                bool(re.match(r'^[A-Z]{2,}\d+[A-Z0-9]*$', text, re.I))
            )

            if is_product:
                url = urljoin(base_url, href) if not href.startswith('http') else href
                products.append({'url': url, 'model': text})

    return products


def test():
    print("="*70)
    print("G7 TABLE PAGINATION - COUNT ALL PRODUCTS")
    print("="*70)

    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    page = browser.new_page()
    page.set_viewport_size({"width": 1280, "height": 720})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    })

    try:
        # Step 1: Navigate to Parker homepage
        print("\n🌐 Navigating to parker.com...")
        page.goto("https://www.parker.com", wait_until="load", timeout=30000)
        time.sleep(3)

        # Step 2: Search for G7 SERIES Solenoid Valves
        print("\n🔍 Searching for 'G7 SERIES Solenoid Valves'...")
        search_input = page.locator('input[type="search"], input[name="q"], input[placeholder*="search" i]').first
        search_input.fill("G7 SERIES Solenoid Valves")
        search_input.press("Enter")
        time.sleep(5)

        # Step 3: Click first G7 result
        print("\n📄 Looking for first G7 result...")
        html_content = page.content()
        soup = BeautifulSoup(html_content, 'html.parser')

        first_result = None
        for selector in ['.search-result a', '.product-item a', 'a[href*="product"]', 'a[href*="series"]']:
            links = soup.select(selector)
            if links:
                for link in links[:5]:
                    href = link.get('href', '')
                    text = link.get_text().strip()
                    if 'g7' in text.lower() or 'g7' in href.lower():
                        first_result = href
                        print(f"  ✓ Found: {text}")
                        break
                if first_result:
                    break

        if not first_result:
            print("  ✗ Could not find G7 result")
            return

        # Navigate to the result
        if not first_result.startswith('http'):
            first_result = urljoin("https://www.parker.com", first_result)

        print(f"\n🌐 Navigating to: {first_result}")
        page.goto(first_result, wait_until="load", timeout=30000)
        time.sleep(5)

        url = first_result

        all_products = {}
        page_num = 1

        print("\n📊 Extracting products with pagination...\n")

        while page_num <= 20:  # Max 20 pages
            # Extract from current page
            html = page.content()
            products = extract_table_products(html, url)

            new_count = 0
            for p in products:
                if p['url'] not in all_products:
                    all_products[p['url']] = p['model']
                    new_count += 1

            print(f"  Page {page_num}: +{new_count} new products (Total: {len(all_products)})")

            # Try to click Next button (supports English "Next" or Danish "Næste")
            next_found = False
            pagination_selectors = [
                # Danish
                'button:has-text("Næste")',
                'a:has-text("Næste")',
                # English
                'button:has-text("Next")',
                'a:has-text("Next")',
                # Symbols (universal)
                'button:has-text("›")',
                'a:has-text("›")',
                'button:has-text(">")',
                # ARIA labels (English or Danish)
                'button[aria-label*="next" i]',
                'button[aria-label*="næste" i]',
            ]

            for selector in pagination_selectors:
                try:
                    btn = page.locator(selector).first
                    if btn.is_visible(timeout=1000):
                        disabled = btn.get_attribute('disabled') or btn.get_attribute('aria-disabled') == 'true'
                        if not disabled:
                            print(f"    → Clicking pagination button (selector: {selector})...")
                            btn.click()
                            time.sleep(3)
                            next_found = True
                            break
                except:
                    pass

            if not next_found:
                print(f"\n  ✓ No more pages (stopped at page {page_num})")
                break

            page_num += 1

        print("\n" + "="*70)
        print(f"✓ TOTAL PRODUCTS FOUND: {len(all_products)}")
        print("="*70)

        # Show first 20
        print("\nFirst 20 products:")
        for i, (url, model) in enumerate(list(all_products.items())[:20], 1):
            print(f"  [{i}] {model}")

        if len(all_products) > 20:
            print(f"\n  ... and {len(all_products) - 20} more")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("\n✓ Test complete! Press Enter to close...")
        input()
        page.close()
        browser.close()
        playwright.stop()


if __name__ == "__main__":
    test()
