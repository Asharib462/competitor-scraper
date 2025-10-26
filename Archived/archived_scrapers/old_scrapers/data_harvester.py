"""
Data Harvester - Comprehensive data collection scraper.
Downloads EVERYTHING: HTML, PDFs, images, JSON, all files.
Approach: Collect everything now, parse/clean later.
"""
import os
import re
import json
import time
import hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import requests


class DataHarvester:
    """
    Harvests ALL data from competitor websites.
    Downloads every file, saves all HTML, creates complete archive.
    """

    def __init__(self, output_dir="harvested_data", headless=True):
        """
        Initialize data harvester.

        Args:
            output_dir: Directory to save all downloaded data
            headless: Run browser in headless mode
        """
        self.output_dir = Path(output_dir)
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.page = None
        self.base_url = None
        self.session_dir = None
        self.manifest = {
            'competitor': None,
            'product_search': None,
            'timestamp': None,
            'pages_scraped': 0,
            'products_found': 0,
            'files_downloaded': {
                'html': [],
                'pdf': [],
                'images': [],
                'json': [],
                'other': []
            },
            'product_urls': []
        }

    def start_browser(self):
        """Start browser."""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)
        self.page = self.browser.new_page()
        self.page.set_viewport_size({"width": 1280, "height": 720})
        self.page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })

    def close_browser(self):
        """Close browser."""
        if self.page:
            self.page.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def create_session_directory(self, competitor_name, product_name):
        """Create directory structure for this scraping session."""
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        session_name = f"{competitor_name}_{product_name.replace(' ', '_')}_{timestamp}"

        self.session_dir = self.output_dir / session_name
        (self.session_dir / "html").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "pdf").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "images").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "json").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "other").mkdir(parents=True, exist_ok=True)

        self.manifest['competitor'] = competitor_name
        self.manifest['product_search'] = product_name
        self.manifest['timestamp'] = timestamp

        print(f"📁 Session directory: {self.session_dir}")

    def navigate_to_site(self, url):
        """Navigate to website."""
        print(f"🌐 Navigating to {url}...")
        self.base_url = '/'.join(url.split('/')[:3])
        self.page.goto(url, wait_until="load", timeout=60000)
        time.sleep(3)

    def smart_search(self, product_name):
        """Search for product."""
        print(f"🔍 Searching for '{product_name}'...")

        search_selectors = [
            'input[type="search"]',
            'input[placeholder*="search" i]',
            'input[name="q"]',
            'input[name="search"]',
            'input[id*="search" i]',
            '#search',
            '[aria-label*="search" i]',
        ]

        for selector in search_selectors:
            try:
                search_box = self.page.wait_for_selector(selector, timeout=2000)
                if search_box:
                    search_box.click()
                    time.sleep(0.5)
                    search_box.fill(product_name)
                    time.sleep(1)
                    search_box.press("Enter")
                    time.sleep(5)
                    print(f"✓ Search executed")
                    return True
            except:
                continue

        print("✗ Could not find search box")
        return False

    def harvest_all_pages(self, max_pages=None):
        """
        Harvest product URLs from ALL pages with pagination.

        Args:
            max_pages: Maximum pages to scrape (None = all)

        Returns:
            List of all product URLs
        """
        all_product_urls = set()
        page_num = 1

        while True:
            if max_pages and page_num > max_pages:
                break

            print(f"\n📄 Page {page_num}/{max_pages or '?'}:")

            # Save this search results page HTML
            self.save_page_html(f"search_page_{page_num}")

            # Extract product links
            page_urls = self.extract_product_links()
            all_product_urls.update(page_urls)

            # Try to go to next page
            if not self.goto_next_page():
                break

            page_num += 1
            time.sleep(2)

        self.manifest['pages_scraped'] = page_num
        self.manifest['product_urls'] = list(all_product_urls)
        print(f"\n✓ Found {len(all_product_urls)} products across {page_num} pages")
        return list(all_product_urls)

    def extract_product_links(self):
        """Extract product links from current page."""
        html = self.page.content()
        soup = BeautifulSoup(html, 'html.parser')
        product_urls = set()

        links = soup.find_all('a', href=True)
        for link in links:
            href = link['href']
            if any(ind in href.lower() for ind in ['/product/', '/p/', '/item/', '-p-']):
                if not any(skip in href.lower() for skip in ['/product-list', '/products/', '/category']):
                    url = self._make_absolute_url(href)
                    if url and url.startswith('http'):
                        product_urls.add(url)

        # Also check product containers
        containers = soup.find_all(['div', 'article', 'li'], class_=re.compile(r'product|item|card', re.I))
        for container in containers:
            link = container.find('a', href=True)
            if link:
                url = self._make_absolute_url(link['href'])
                if url and url.startswith('http'):
                    product_urls.add(url)

        print(f"  → {len(product_urls)} product links")
        return list(product_urls)

    def goto_next_page(self):
        """Navigate to next page of results."""
        next_selectors = [
            'a.next',
            'a[rel="next"]',
            'a[aria-label*="Next" i]',
            'button.next',
            'a:has-text("Next")',
            'a:has-text("›")',
            'a:has-text(">")',
        ]

        for selector in next_selectors:
            try:
                next_button = self.page.wait_for_selector(selector, timeout=2000)
                if next_button:
                    classes = next_button.get_attribute('class') or ''
                    disabled = next_button.get_attribute('disabled')

                    if 'disabled' not in classes.lower() and not disabled:
                        print(f"  → Next page...")
                        next_button.click()
                        time.sleep(4)
                        return True
            except:
                continue

        return False

    def harvest_product_data(self, product_url):
        """
        Harvest ALL data from a single product page.
        Downloads: HTML, PDFs, images, JSON, everything!
        """
        print(f"📦 Harvesting: {product_url}")

        try:
            self.page.goto(product_url, wait_until="load", timeout=60000)
            time.sleep(3)
        except Exception as e:
            print(f"  ✗ Failed to load: {e}")
            return

        # Generate safe filename from URL
        url_hash = hashlib.md5(product_url.encode()).hexdigest()[:8]
        product_id = self._url_to_filename(product_url) + "_" + url_hash

        # 1. Save raw HTML
        html_file = self.save_page_html(f"product_{product_id}")
        print(f"  ✓ HTML saved")

        # 2. Download all PDFs on the page
        pdf_count = self.download_all_pdfs(product_id)
        if pdf_count:
            print(f"  ✓ {pdf_count} PDFs downloaded")

        # 3. Check for JSON/API data
        self.capture_network_json(product_id)

        # 4. Save page screenshot (just one for reference)
        self.save_screenshot(product_id)
        print(f"  ✓ Screenshot saved")

    def save_page_html(self, filename):
        """Save current page HTML."""
        html_content = self.page.content()
        filepath = self.session_dir / "html" / f"{filename}.html"
        filepath.write_text(html_content, encoding='utf-8')
        self.manifest['files_downloaded']['html'].append(str(filepath))
        return filepath

    def download_all_pdfs(self, product_id):
        """Download all PDFs found on the page."""
        html = self.page.content()
        soup = BeautifulSoup(html, 'html.parser')

        pdf_links = soup.find_all('a', href=re.compile(r'\.pdf', re.I))
        count = 0

        for i, link in enumerate(pdf_links, 1):
            href = link.get('href')
            if href:
                pdf_url = self._make_absolute_url(href)
                if pdf_url:
                    try:
                        response = requests.get(pdf_url, timeout=30)
                        if response.status_code == 200:
                            filename = f"{product_id}_datasheet_{i}.pdf"
                            filepath = self.session_dir / "pdf" / filename
                            filepath.write_bytes(response.content)
                            self.manifest['files_downloaded']['pdf'].append(str(filepath))
                            count += 1
                    except:
                        pass

        return count

    def download_all_images(self, product_id):
        """Download all images from the page."""
        html = self.page.content()
        soup = BeautifulSoup(html, 'html.parser')

        images = soup.find_all('img', src=True)
        count = 0
        max_images = 20  # Limit to avoid downloading too many

        for i, img in enumerate(images[:max_images], 1):
            src = img.get('src') or img.get('data-src')
            if src:
                img_url = self._make_absolute_url(src)
                if img_url and img_url.startswith('http'):
                    try:
                        response = requests.get(img_url, timeout=10)
                        if response.status_code == 200:
                            # Get extension from URL or content-type
                            ext = self._get_file_extension(img_url, response.headers.get('content-type'))
                            filename = f"{product_id}_img_{i}{ext}"
                            filepath = self.session_dir / "images" / filename
                            filepath.write_bytes(response.content)
                            self.manifest['files_downloaded']['images'].append(str(filepath))
                            count += 1
                    except:
                        pass

        return count

    def capture_network_json(self, product_id):
        """Capture any JSON data from page/API calls."""
        # Try to extract JSON from page content
        html = self.page.content()

        # Look for JSON in script tags
        soup = BeautifulSoup(html, 'html.parser')
        scripts = soup.find_all('script', type='application/json')

        for i, script in enumerate(scripts, 1):
            try:
                json_data = json.loads(script.string)
                filename = f"{product_id}_data_{i}.json"
                filepath = self.session_dir / "json" / filename
                filepath.write_text(json.dumps(json_data, indent=2), encoding='utf-8')
                self.manifest['files_downloaded']['json'].append(str(filepath))
            except:
                pass

    def save_screenshot(self, product_id):
        """Save screenshot of the page."""
        try:
            filepath = self.session_dir / "images" / f"{product_id}_screenshot.png"
            self.page.screenshot(path=str(filepath), full_page=True)
            self.manifest['files_downloaded']['images'].append(str(filepath))
        except:
            pass

    def _url_to_filename(self, url):
        """Convert URL to safe filename."""
        # Extract last part of URL path
        parts = url.rstrip('/').split('/')
        name = parts[-1] if parts else 'page'
        # Remove invalid characters
        name = re.sub(r'[^\w\-]', '_', name)
        return name[:50]  # Limit length

    def _get_file_extension(self, url, content_type=None):
        """Get file extension from URL or content type."""
        if url.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg')):
            return url[url.rfind('.'):]

        if content_type:
            if 'jpeg' in content_type or 'jpg' in content_type:
                return '.jpg'
            elif 'png' in content_type:
                return '.png'
            elif 'gif' in content_type:
                return '.gif'
            elif 'webp' in content_type:
                return '.webp'

        return '.jpg'  # Default

    def _make_absolute_url(self, url):
        """Convert relative URL to absolute."""
        if not url:
            return None
        if url.startswith('http'):
            return url
        if url.startswith('//'):
            return 'https:' + url
        if url.startswith('/'):
            return self.base_url + url
        return None

    def save_manifest(self):
        """Save manifest file with all download info."""
        manifest_path = self.session_dir / "manifest.json"
        manifest_path.write_text(json.dumps(self.manifest, indent=2), encoding='utf-8')
        print(f"\n📋 Manifest saved: {manifest_path}")

    def harvest(self, competitor_url, competitor_name, product_name, max_pages=None, max_products=None):
        """
        Main harvesting workflow.

        Args:
            competitor_url: Competitor website URL
            competitor_name: Name of competitor (for folder organization)
            product_name: Product to search for
            max_pages: Max search result pages to scrape (None = all)
            max_products: Max products to download (None = all)

        Returns:
            Path to session directory with all data
        """
        try:
            # Setup
            self.create_session_directory(competitor_name, product_name)
            self.start_browser()

            # Navigate and search
            self.navigate_to_site(competitor_url)
            if not self.smart_search(product_name):
                return None

            # Collect ALL product URLs from ALL pages
            print(f"\n{'='*60}")
            print("PHASE 1: Collecting product URLs from all pages")
            print(f"{'='*60}")
            product_urls = self.harvest_all_pages(max_pages=max_pages)

            if not product_urls:
                print("No products found")
                return None

            # Limit products if specified
            if max_products:
                product_urls = product_urls[:max_products]

            self.manifest['products_found'] = len(product_urls)

            # Download EVERYTHING from each product
            print(f"\n{'='*60}")
            print(f"PHASE 2: Harvesting {len(product_urls)} products (complete data download)")
            print(f"{'='*60}")

            for i, url in enumerate(product_urls, 1):
                print(f"\n[{i}/{len(product_urls)}]", end=" ")
                self.harvest_product_data(url)
                time.sleep(2)  # Be polite

            # Save manifest
            self.save_manifest()

            # Summary
            print(f"\n{'='*60}")
            print("HARVEST COMPLETE")
            print(f"{'='*60}")
            print(f"📊 Summary:")
            print(f"  • Pages scraped: {self.manifest['pages_scraped']}")
            print(f"  • Products found: {self.manifest['products_found']}")
            print(f"  • HTML files: {len(self.manifest['files_downloaded']['html'])}")
            print(f"  • PDFs: {len(self.manifest['files_downloaded']['pdf'])}")
            print(f"  • Images: {len(self.manifest['files_downloaded']['images'])}")
            print(f"  • JSON files: {len(self.manifest['files_downloaded']['json'])}")
            print(f"\n📁 All data saved to: {self.session_dir}")

            return self.session_dir

        finally:
            self.close_browser()
