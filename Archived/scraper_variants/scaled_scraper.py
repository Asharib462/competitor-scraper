"""
Scaled version of the working test scraper.
Goes to G7 page → Extracts products from table → Downloads PDFs for each
"""
import re
import time
from pathlib import Path
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import requests


def download_pdfs_from_section(page, base_url, output_dir, product_id):
    """
    Download all PDFs, prioritizing the "Relaterede dokumenter" (Related Documents) section.
    This is the EXACT code that worked in the test.
    """
    count = 0
    downloaded_urls = set()

    section_headings = [
        'Relaterede dokumenter',
        'Related documents',
        'Relaterede Dokumenter',
        'Related Documents',
        'relaterede dokumenter',
        'related documents',
    ]

    print("\n🔍 Looking for document section to click...")

    # Scroll down
    print("  → Scrolling down to find section...")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    time.sleep(3)

    # Try to click the section to expand it
    section_clicked = False
    for heading_text in section_headings:
        try:
            element = page.get_by_text(heading_text, exact=False).first

            if element.is_visible(timeout=5000):
                print(f"  → Found '{heading_text}' - scrolling into view...")
                element.scroll_into_view_if_needed()
                time.sleep(2)

                print(f"  → Clicking '{heading_text}' to expand section...")
                element.click(force=True)
                print(f"  → Waiting for PDFs to load...")
                time.sleep(8)
                section_clicked = True
                print(f"  ✓ Section clicked and expanded!")
                break
        except Exception as e:
            continue

    if not section_clicked:
        print(f"  ⚠️  Could not find clickable section")

    # Get HTML and find PDFs
    html = page.content()
    soup = BeautifulSoup(html, 'html.parser')

    # Find the related documents section
    related_docs_section = None
    for heading_text in section_headings:
        for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'div', 'span', 'p']:
            headings = soup.find_all(tag)
            for heading in headings:
                if heading_text.lower() in heading.get_text().lower():
                    related_docs_section = heading.find_parent(['div', 'section', 'article'])

                    if related_docs_section:
                        test_links = related_docs_section.find_all('a', href=re.compile(r'\.pdf', re.I))
                        if len(test_links) == 0:
                            bigger_parent = related_docs_section.find_parent(['div', 'section', 'article'])
                            if bigger_parent:
                                test_links_bigger = bigger_parent.find_all('a', href=re.compile(r'\.pdf', re.I))
                                if len(test_links_bigger) > 0:
                                    related_docs_section = bigger_parent

                    if not related_docs_section:
                        related_docs_section = heading.find_next_sibling(['div', 'ul', 'section'])

                    if related_docs_section:
                        print(f"\n  [DEBUG] Found section, checking for PDF links...")
                        break
            if related_docs_section:
                break
        if related_docs_section:
            break

    # Download PDFs from the section
    if related_docs_section:
        pdf_links = related_docs_section.find_all('a', href=re.compile(r'\.pdf', re.I))
        print(f"  → {len(pdf_links)} PDF links in section")
        print()

        for i, link in enumerate(pdf_links, 1):
            href = link.get('href')
            if href:
                pdf_url = urljoin(base_url, href) if not href.startswith('http') else href
                if pdf_url and pdf_url not in downloaded_urls:
                    filename = pdf_url.split('/')[-1]

                    try:
                        print(f"  [{i}] Downloading: {filename}")
                        print(f"      URL: {pdf_url}")

                        # Get cookies from browser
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
                            downloaded_urls.add(pdf_url)
                            count += 1
                            size_mb = len(response.content) / (1024 * 1024)
                            print(f"      ✓ Saved ({size_mb:.2f} MB)\n")
                        else:
                            print(f"      ✗ HTTP {response.status_code}\n")
                    except Exception as e:
                        print(f"      ✗ Error: {str(e)[:100]}\n")

    # Fallback - download any PDFs found
    if count == 0:
        print(f"\n⚠️  Downloading all PDFs found on page...\n")
        all_pdf_links = soup.find_all('a', href=re.compile(r'\.pdf', re.I))
        print(f"  → {len(all_pdf_links)} PDF links on entire page\n")

        for i, link in enumerate(all_pdf_links[:10], 1):
            href = link.get('href')

            if href:
                pdf_url = urljoin(base_url, href) if not href.startswith('http') else href
                if pdf_url and pdf_url not in downloaded_urls:
                    filename = pdf_url.split('/')[-1]

                    print(f"  [{i}] Downloading: {filename}")
                    print(f"      URL: {pdf_url}")

                    try:
                        cookies = page.context.cookies()
                        session = requests.Session()
                        for cookie in cookies:
                            session.cookies.set(cookie['name'], cookie['value'])

                        headers = {
                            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
                            'Referer': base_url
                        }
                        response = session.get(pdf_url, headers=headers, timeout=30)

                        if response.status_code == 200:
                            pdf_path = output_dir / filename
                            pdf_path.write_bytes(response.content)
                            downloaded_urls.add(pdf_url)
                            count += 1
                            size_mb = len(response.content) / (1024 * 1024)
                            print(f"      ✓ Saved ({size_mb:.2f} MB)\n")
                        else:
                            print(f"      ✗ HTTP {response.status_code}\n")

                    except Exception as e:
                        print(f"      ✗ Error: {str(e)[:100]}\n")

    return count


def extract_products_from_table(page):
    """Extract product URLs from table on current page"""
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


def main():
    # Settings
    G7_PAGE = "https://ph.parker.com/dk/en/g7-general-purpose-solenoid-valves"
    MAX_PRODUCTS = 2  # Number of products to scrape

    output_dir = Path("scaled_output")
    output_dir.mkdir(exist_ok=True)

    print("="*70)
    print("SCALED SCRAPER - Based on Working Test")
    print("="*70)
    print(f"Category page: {G7_PAGE}")
    print(f"Max products: {MAX_PRODUCTS}")
    print(f"Output: {output_dir.absolute()}")
    print()

    # Start browser
    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    page = browser.new_page()
    page.set_viewport_size({"width": 1280, "height": 720})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    })

    try:
        # Step 1: Go to G7 category page
        print("Step 1: Going to G7 category page...")
        page.goto(G7_PAGE, wait_until="load", timeout=30000)
        time.sleep(5)
        print("  ✓ Page loaded\n")

        # Step 2: Extract product URLs from table
        print("Step 2: Extracting products from table...")
        products = extract_products_from_table(page)
        print(f"  ✓ Found {len(products)} products")

        # Limit to max products
        products = products[:MAX_PRODUCTS]
        print(f"  → Processing first {len(products)} products\n")

        # Step 3: Visit each product and download PDFs
        for i, product_url in enumerate(products, 1):
            print("\n" + "="*70)
            print(f"Product {i}/{len(products)}")
            print("="*70)
            print(f"URL: {product_url}\n")

            # Navigate to product page
            print(f"🌐 Navigating to product page...")
            page.goto(product_url, wait_until="load", timeout=30000)
            time.sleep(5)

            # Extract product ID from URL
            product_id = product_url.split('/')[-1]

            # Download PDFs
            print("\n" + "="*70)
            print("DOWNLOADING DOCUMENTS")
            print("="*70)

            base_url = 'https://ph.parker.com'
            pdf_count = download_pdfs_from_section(page, base_url, output_dir, product_id)

            print("="*70)
            print(f"✓ Product {i} complete - Downloaded {pdf_count} PDFs")
            print("="*70)

        # Final summary
        print("\n" + "="*70)
        print("✓ ALL DONE!")
        print("="*70)
        print(f"  • Products processed: {len(products)}")
        print(f"  • Output directory: {output_dir.absolute()}")

        # List all downloaded files
        all_pdfs = list(output_dir.glob("*.pdf"))
        if all_pdfs:
            print(f"\n📄 Total PDFs downloaded: {len(all_pdfs)}")
            for i, pdf_file in enumerate(sorted(all_pdfs), 1):
                size_mb = pdf_file.stat().st_size / (1024 * 1024)
                print(f"  [{i}] {pdf_file.name} ({size_mb:.2f} MB)")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("\n✓ Scraping complete!")
        time.sleep(3)
        page.close()
        browser.close()
        playwright.stop()


if __name__ == "__main__":
    main()
