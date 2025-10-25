"""
Test script to download product documents from "Relaterede dokumenter" section.
Tests the enhanced PDF downloading with better naming and section detection.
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
    Supports both Danish and English versions of the section.

    Args:
        page: Playwright page object (needed to click and expand sections)
        base_url: Base URL for resolving relative links
        output_dir: Directory to save PDFs
        product_id: Product identifier for filename
    """
    count = 0
    downloaded_urls = set()  # Track downloaded URLs to avoid duplicates

    # Step 1: Try to find and CLICK on "Relaterede dokumenter" / "Related documents" section
    section_headings = [
        'Relaterede dokumenter',  # Danish
        'Related documents',       # English
        'Relaterede Dokumenter',   # Danish (capitalized)
        'Related Documents',       # English (capitalized)
        'relaterede dokumenter',   # Danish (lowercase)
        'related documents',       # English (lowercase)
    ]

    print("\n🔍 Looking for document section to click...")

    # First, scroll down to make sure the section is visible
    print("  → Scrolling down to find section...")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    time.sleep(3)  # Wait longer after scrolling

    # Try to click the section to expand it
    section_clicked = False
    for heading_text in section_headings:
        # Try different selectors that might contain this text
        # Use more flexible selectors that find ANY element with this text
        try:
            # Try to find element containing this exact text
            element = page.get_by_text(heading_text, exact=False).first

            if element.is_visible(timeout=5000):  # Increased timeout
                print(f"  → Found '{heading_text}' - scrolling into view...")
                element.scroll_into_view_if_needed()
                time.sleep(2)

                print(f"  → Clicking '{heading_text}' to expand section...")
                element.click(force=True)  # Force click in case element is covered
                print(f"  → Waiting for PDFs to load...")
                time.sleep(8)  # Wait even longer for content to load
                section_clicked = True
                print(f"  ✓ Section clicked and expanded!")
                break
        except Exception as e:
            print(f"  → Could not find/click '{heading_text}': {str(e)[:70]}")
            continue

    if not section_clicked:
        print(f"  ⚠️  Could not find clickable section - trying alternative approach...")

        # Alternative: Look for any clickable element with this text pattern
        for heading_text in section_headings:
            try:
                elements = page.locator(f"text={heading_text}").all()
                if elements:
                    for element in elements:
                        try:
                            element.scroll_into_view_if_needed()
                            time.sleep(1)
                            element.click()
                            time.sleep(3)
                            section_clicked = True
                            print(f"  ✓ Clicked on '{heading_text}' (alternative method)")
                            break
                        except:
                            continue
                if section_clicked:
                    break
            except:
                continue

    # Step 2: Now extract the HTML and find PDFs
    html = page.content()
    soup = BeautifulSoup(html, 'html.parser')

    # Find the expanded section - use broader search
    related_docs_section = None
    for heading_text in section_headings:
        for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'div', 'span', 'p']:
            headings = soup.find_all(tag)
            for heading in headings:
                if heading_text.lower() in heading.get_text().lower():
                    # Try to find the parent container (go up multiple levels if needed)
                    related_docs_section = heading.find_parent(['div', 'section', 'article'])

                    # If we found a parent, check if it has PDFs
                    # If not, try to expand the search area
                    if related_docs_section:
                        test_links = related_docs_section.find_all('a', href=re.compile(r'\.pdf', re.I))
                        if len(test_links) == 0:
                            # Try getting a bigger parent container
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

    # Step 3: Download PDFs from the related documents section (if found)
    if related_docs_section:
        pdf_links = related_docs_section.find_all('a', href=re.compile(r'\.pdf', re.I))
        print(f"  → {len(pdf_links)} PDF links in section")

        # Debug: print section structure if no PDFs found
        if len(pdf_links) == 0:
            print(f"  [DEBUG] No PDFs in section. Checking all links in section...")
            all_links = related_docs_section.find_all('a', href=True)
            print(f"  [DEBUG] Total links in section: {len(all_links)}")
            if len(all_links) > 0:
                print(f"  [DEBUG] First few links:")
                for link in all_links[:5]:
                    print(f"    - {link.get('href')[:100]}")
        print()

        for i, link in enumerate(pdf_links, 1):
            href = link.get('href')
            if href:
                pdf_url = urljoin(base_url, href) if not href.startswith('http') else href
                if pdf_url and pdf_url not in downloaded_urls:
                    # Extract original filename from URL to preserve it
                    filename = pdf_url.split('/')[-1]

                    try:
                        print(f"  [{i}] Downloading: {filename}")
                        print(f"      URL: {pdf_url}")

                        # Get cookies from browser session
                        cookies = page.context.cookies()
                        session = requests.Session()
                        for cookie in cookies:
                            session.cookies.set(cookie['name'], cookie['value'])

                        # Download with requests using browser cookies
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

    # Step 3: Fallback - download any other PDFs on the page (if we didn't find the section)
    # Use Playwright's request context to download (maintains session while avoiding tab opening)
    if count == 0:
        print(f"\n⚠️  Downloading all PDFs found on page using Playwright request context...\n")
        all_pdf_links = soup.find_all('a', href=re.compile(r'\.pdf', re.I))
        print(f"  → {len(all_pdf_links)} PDF links on entire page\n")

        for i, link in enumerate(all_pdf_links[:10], 1):  # Limit 10 PDFs per product
            href = link.get('href')
            link_text = link.get_text(strip=True)

            if href:
                pdf_url = urljoin(base_url, href) if not href.startswith('http') else href
                if pdf_url and pdf_url not in downloaded_urls:
                    # Extract original filename from URL to preserve it
                    filename = pdf_url.split('/')[-1]

                    print(f"  [{i}] Downloading: {filename}")
                    print(f"      URL: {pdf_url}")

                    try:
                        # Get cookies from browser session
                        cookies = page.context.cookies()
                        session = requests.Session()
                        for cookie in cookies:
                            session.cookies.set(cookie['name'], cookie['value'])

                        # Download with requests using browser cookies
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
                            print(f"      ✓ Saved as: {filename} ({size_mb:.2f} MB)\n")
                        else:
                            print(f"      ✗ HTTP {response.status_code}\n")

                    except Exception as e:
                        print(f"      ✗ Error: {str(e)[:100]}\n")

    return count


def test():
    print("="*70)
    print("TEST: Document Download from Product Page")
    print("="*70)

    # Create output directory
    output_dir = Path("test_documents")
    output_dir.mkdir(exist_ok=True)
    print(f"\n📁 Output directory: {output_dir.absolute()}\n")

    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    page = browser.new_page()
    page.set_viewport_size({"width": 1280, "height": 720})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    })

    try:
        # Directly navigate to a known G7 product page for testing
        # This is the product from the example image (20CC04EP7B7G)
        test_product_url = "https://ph.parker.com/dk/da/product/g7-general-purpose-solenoid-valves/20cc04ep7b7g-20cc04ep7b7g"

        print(f"🌐 Navigating directly to test product page...")
        print(f"   URL: {test_product_url}\n")

        page.goto(test_product_url, wait_until="load", timeout=30000)
        time.sleep(5)

        first_product_url = test_product_url

        # Step 5: Click on section and download documents
        print("\n" + "="*70)
        print("DOWNLOADING DOCUMENTS")
        print("="*70)

        base_url = '/'.join(first_product_url.split('/')[:3])
        product_id = "20CC04EP7B7G"  # Example product ID

        pdf_count = download_pdfs_from_section(page, base_url, output_dir, product_id)

        # Summary
        print("="*70)
        print(f"✓ DOWNLOAD COMPLETE")
        print("="*70)
        print(f"  • Total PDFs downloaded: {pdf_count}")
        print(f"  • Saved to: {output_dir.absolute()}")

        # List downloaded files
        if pdf_count > 0:
            print(f"\n📄 Downloaded files:")
            for i, pdf_file in enumerate(sorted(output_dir.glob("*.pdf")), 1):
                size_mb = pdf_file.stat().st_size / (1024 * 1024)
                print(f"  [{i}] {pdf_file.name} ({size_mb:.2f} MB)")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("\n✓ Test complete!")
        time.sleep(3)  # Brief pause to review results
        page.close()
        browser.close()
        playwright.stop()


if __name__ == "__main__":
    test()
