"""
SIMPLE Parker Scraper - No Overcomplications
Just gets products from table and downloads PDFs
"""
import time
from pathlib import Path
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import requests
import re


def get_products_from_table(page):
    """Simply extract product URLs from table on current page"""
    html = page.content()
    soup = BeautifulSoup(html, 'html.parser')

    products = []
    tables = soup.find_all('table')

    for table in tables:
        links = table.find_all('a', href=True)
        for link in links:
            href = link['href']
            if '/product/' in href:
                full_url = urljoin('https://ph.parker.com', href)
                products.append(full_url)

    return products


def download_pdfs(page, base_url, output_dir):
    """Download PDFs from current product page"""
    count = 0

    print("\n  🔍 Looking for document section...")

    # Scroll down
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    time.sleep(3)

    # Try to click document section
    section_headings = ['Relaterede dokumenter', 'Related documents']

    for heading in section_headings:
        try:
            element = page.get_by_text(heading, exact=False).first
            if element.is_visible(timeout=5000):
                print(f"  → Found '{heading}' - clicking...")
                element.scroll_into_view_if_needed()
                time.sleep(2)
                element.click(force=True)
                time.sleep(8)
                print(f"  ✓ Section expanded!")
                break
        except:
            continue

    # Get PDFs
    html = page.content()
    soup = BeautifulSoup(html, 'html.parser')

    # Find section
    related_section = None
    for heading in section_headings:
        for tag in ['h1', 'h2', 'h3', 'h4', 'div', 'span']:
            elements = soup.find_all(tag)
            for elem in elements:
                if heading.lower() in elem.get_text().lower():
                    related_section = elem.find_parent(['div', 'section'])
                    if related_section:
                        break
            if related_section:
                break
        if related_section:
            break

    if related_section:
        pdf_links = related_section.find_all('a', href=re.compile(r'\.pdf', re.I))
        print(f"  → {len(pdf_links)} PDFs found\n")

        for i, link in enumerate(pdf_links, 1):
            href = link.get('href')
            if href:
                pdf_url = urljoin(base_url, href) if not href.startswith('http') else href
                filename = pdf_url.split('/')[-1]

                try:
                    print(f"  [{i}] {filename}")

                    # Get cookies
                    cookies = page.context.cookies()
                    session = requests.Session()
                    for cookie in cookies:
                        session.cookies.set(cookie['name'], cookie['value'])

                    # Download
                    headers = {
                        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
                        'Referer': base_url
                    }
                    response = session.get(pdf_url, headers=headers, timeout=30)

                    if response.status_code == 200:
                        pdf_path = output_dir / filename
                        pdf_path.write_bytes(response.content)
                        size_mb = len(response.content) / (1024 * 1024)
                        print(f"      ✓ Saved ({size_mb:.2f} MB)\n")
                        count += 1
                    else:
                        print(f"      ✗ HTTP {response.status_code}\n")
                except Exception as e:
                    print(f"      ✗ Error: {str(e)[:50]}\n")
    else:
        print("  ⚠️  No document section found\n")

    return count


def main():
    # Settings
    HOMEPAGE = "https://ph.parker.com"
    SEARCH_TERM = "G7 solenoid valves"
    MAX_PRODUCTS = 2

    output_dir = Path("simple_output")
    output_dir.mkdir(exist_ok=True)

    print("="*70)
    print("SIMPLE PARKER SCRAPER")
    print("="*70)
    print(f"Homepage: {HOMEPAGE}")
    print(f"Search: {SEARCH_TERM}")
    print(f"Max products: {MAX_PRODUCTS}")
    print(f"Output: {output_dir}")
    print()

    # Start browser
    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    page = browser.new_page()
    page.set_viewport_size({"width": 1280, "height": 720})

    try:
        # Step 1: Go to homepage
        print("Step 1: Going to Parker homepage...")
        page.goto(HOMEPAGE, wait_until="load", timeout=60000)
        time.sleep(3)

        # Step 2: Search for product
        print(f"Step 2: Searching for '{SEARCH_TERM}'...")
        search_box = page.locator('input[type="search"]').first
        search_box.fill(SEARCH_TERM)
        time.sleep(1)
        search_box.press('Enter')
        time.sleep(5)
        print("  ✓ Search completed")

        # Step 3: Extract products from table
        print("Step 3: Extracting products from table...")
        products = get_products_from_table(page)
        print(f"  → Found {len(products)} products")

        # Limit to max products
        products = products[:MAX_PRODUCTS]
        print(f"  → Processing first {len(products)} products\n")

        # Step 4: Visit each product and download PDFs
        for i, product_url in enumerate(products, 1):
            print(f"\n{'='*70}")
            print(f"Product {i}/{len(products)}")
            print(f"{'='*70}")
            print(f"URL: {product_url}")

            # Navigate to product
            page.goto(product_url, wait_until="load", timeout=60000)
            time.sleep(5)

            # Download PDFs
            pdf_count = download_pdfs(page, 'https://ph.parker.com', output_dir)
            print(f"  → Downloaded {pdf_count} PDFs")

        print(f"\n{'='*70}")
        print("✓ DONE!")
        print(f"{'='*70}")
        print(f"Check {output_dir} for downloaded PDFs")

    finally:
        time.sleep(2)
        browser.close()
        playwright.stop()


if __name__ == "__main__":
    main()
