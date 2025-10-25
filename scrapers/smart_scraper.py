"""
Smart Traditional Scraper - No API keys needed!
Uses intelligent heuristics and patterns to scrape any website.
Handles HTML, JSON, and PDF formats.
"""
import re
import json
import time
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import requests


class SmartScraper:
    """
    Intelligent scraper using heuristics and pattern matching.
    Works without AI APIs - completely free!
    """

    def __init__(self, headless=True):
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.page = None
        self.base_url = None

    def start_browser(self):
        """Start Playwright browser."""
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

    def navigate_to_site(self, url):
        """Navigate to website."""
        print(f"Navigating to {url}...")
        self.base_url = '/'.join(url.split('/')[:3])  # Get base URL
        self.page.goto(url, wait_until="load", timeout=60000)
        time.sleep(3)

    def smart_search(self, product_name):
        """
        Intelligently find and use search functionality.
        Tries multiple strategies.
        """
        print(f"Searching for '{product_name}'...")

        # Strategy 1: Try common search input selectors
        search_selectors = [
            'input[type="search"]',
            'input[placeholder*="search" i]',
            'input[placeholder*="Search" i]',
            'input[name="q"]',
            'input[name="search"]',
            'input[id*="search" i]',
            '#search',
            '.search-input',
            '[aria-label*="search" i]',
            'input.search',
        ]

        for selector in search_selectors:
            try:
                search_box = self.page.wait_for_selector(selector, timeout=2000)
                if search_box:
                    print(f"✓ Found search box: {selector}")
                    # Click to activate
                    search_box.click()
                    time.sleep(0.5)
                    # Type search term
                    search_box.fill(product_name)
                    time.sleep(1)
                    # Submit
                    search_box.press("Enter")
                    time.sleep(5)
                    return True
            except:
                continue

        print("✗ No search box found with common selectors")
        return False

    def extract_product_links(self):
        """
        Extract product links from current page using smart heuristics.
        """
        print("Extracting product links...")
        html = self.page.content()
        soup = BeautifulSoup(html, 'html.parser')

        product_urls = set()

        # Strategy 1: Find links with 'product' in href
        links = soup.find_all('a', href=True)
        for link in links:
            href = link['href']
            # Look for product indicators in URL
            if any(indicator in href.lower() for indicator in ['/product/', '/p/', '/item/', '-p-', '/products/']):
                # Avoid category/list pages
                if not any(skip in href.lower() for skip in ['/product-list', '/products/', '/category', '/categories']):
                    url = self._make_absolute_url(href)
                    if url and url.startswith('http'):
                        product_urls.add(url)

        # Strategy 2: Find links inside product cards/containers
        product_containers = soup.find_all(['div', 'article', 'li'], class_=re.compile(r'product|item|card', re.I))
        for container in product_containers:
            link = container.find('a', href=True)
            if link:
                url = self._make_absolute_url(link['href'])
                if url and url.startswith('http'):
                    product_urls.add(url)

        # Strategy 3: Find links with data-product attributes
        data_links = soup.find_all('a', attrs={'data-product': True})
        for link in data_links:
            url = self._make_absolute_url(link['href'])
            if url:
                product_urls.add(url)

        product_urls = list(product_urls)
        print(f"✓ Found {len(product_urls)} product links")
        return product_urls

    def check_if_category_page(self, url):
        """
        Check if URL is a category page (not an actual product).
        """
        category_indicators = [
            '/product-list', '/products/', '/category', '/categories',
            '/collection', '/catalog', '/browse', '/search'
        ]
        return any(indicator in url.lower() for indicator in category_indicators)

    def navigate_into_category(self, category_url):
        """
        If we landed on a category page, navigate into it to find real products.
        """
        print(f"Category page detected. Navigating deeper...")
        self.page.goto(category_url, wait_until="load", timeout=60000)
        time.sleep(3)

        # Extract product links from category page
        return self.extract_product_links()

    def extract_product_data(self, product_url):
        """
        Extract all data from a product page.
        Handles HTML, JSON, and detects PDFs.
        """
        print(f"Extracting: {product_url}")

        try:
            self.page.goto(product_url, wait_until="load", timeout=60000)
            time.sleep(3)
        except:
            return {'url': product_url, 'error': 'Failed to load page'}

        # Check content type
        content = self.page.content()

        # Try to detect JSON
        if content.strip().startswith('{') or content.strip().startswith('['):
            return self._extract_from_json(product_url, content)

        # Otherwise, extract from HTML
        return self._extract_from_html(product_url, content)

    def _extract_from_json(self, url, content):
        """Extract data from JSON response."""
        try:
            data = json.loads(content)
            return {
                'source': 'JSON',
                'url': url,
                'data': data
            }
        except:
            return {'url': url, 'error': 'Invalid JSON'}

    def _extract_from_html(self, url, html):
        """
        Extract product data from HTML using intelligent parsing.
        """
        soup = BeautifulSoup(html, 'html.parser')

        product = {
            'url': url,
            'source': 'HTML',
            'name': None,
            'model': None,
            'description': None,
            'specifications': {},
            'images': [],
            'datasheet_url': None
        }

        # Extract product name
        product['name'] = self._extract_product_name(soup)

        # Extract model number
        product['model'] = self._extract_model_number(soup)

        # Extract description
        product['description'] = self._extract_description(soup)

        # Extract specifications (most important!)
        product['specifications'] = self._extract_specifications(soup)

        # Extract images
        product['images'] = self._extract_images(soup)

        # Find datasheet/PDF
        product['datasheet_url'] = self._find_datasheet(soup)

        return product

    def _extract_product_name(self, soup):
        """Extract product name from page."""
        # Try common selectors
        name_selectors = [
            'h1',
            '.product-title',
            '.product-name',
            '[itemprop="name"]',
            'h1.title',
            '.page-title',
        ]

        for selector in name_selectors:
            elem = soup.select_one(selector)
            if elem:
                return elem.get_text(strip=True)

        return None

    def _extract_model_number(self, soup):
        """Extract model/part number."""
        # Look for common patterns
        patterns = [
            r'(?:Model|Part|SKU|Item|Article)\s*(?:Number|No\.?|#)?\s*:?\s*([A-Z0-9\-]+)',
            r'(?:P/N|MPN)\s*:?\s*([A-Z0-9\-]+)',
        ]

        text = soup.get_text()
        for pattern in patterns:
            match = re.search(pattern, text, re.I)
            if match:
                return match.group(1)

        # Try data attributes
        model_attrs = soup.find(attrs={'data-model': True}) or soup.find(attrs={'data-sku': True})
        if model_attrs:
            return model_attrs.get('data-model') or model_attrs.get('data-sku')

        return None

    def _extract_description(self, soup):
        """Extract product description."""
        desc_selectors = [
            '.description',
            '.product-description',
            '[itemprop="description"]',
            '#description',
        ]

        for selector in desc_selectors:
            elem = soup.select_one(selector)
            if elem:
                return elem.get_text(strip=True)[:500]  # Limit length

        return None

    def _extract_specifications(self, soup):
        """
        Extract technical specifications from page.
        This is the core function - extracts all specs intelligently.
        """
        specs = {}

        # Strategy 1: Extract from tables
        specs.update(self._extract_specs_from_tables(soup))

        # Strategy 2: Extract from definition lists (dl/dt/dd)
        specs.update(self._extract_specs_from_dl(soup))

        # Strategy 3: Extract from labeled divs/spans
        specs.update(self._extract_specs_from_labels(soup))

        # Strategy 4: Extract from key-value pairs in text
        specs.update(self._extract_specs_from_text(soup))

        return specs

    def _extract_specs_from_tables(self, soup):
        """Extract specs from HTML tables."""
        specs = {}
        tables = soup.find_all('table')

        for table in tables:
            rows = table.find_all('tr')
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 2:
                    key = cells[0].get_text(strip=True)
                    value = cells[1].get_text(strip=True)
                    if key and value:
                        specs[key] = value

        return specs

    def _extract_specs_from_dl(self, soup):
        """Extract specs from definition lists."""
        specs = {}
        dls = soup.find_all('dl')

        for dl in dls:
            dts = dl.find_all('dt')
            dds = dl.find_all('dd')
            for dt, dd in zip(dts, dds):
                key = dt.get_text(strip=True)
                value = dd.get_text(strip=True)
                if key and value:
                    specs[key] = value

        return specs

    def _extract_specs_from_labels(self, soup):
        """Extract specs from labeled elements."""
        specs = {}

        # Find elements with spec-related classes
        spec_containers = soup.find_all(['div', 'span', 'p'], class_=re.compile(r'spec|specification|attribute|feature', re.I))

        for container in spec_containers:
            # Look for label-value pattern
            label = container.find(['label', 'strong', 'b', 'span'])
            if label:
                key = label.get_text(strip=True).rstrip(':')
                value = container.get_text(strip=True).replace(key, '').strip()
                if key and value:
                    specs[key] = value

        return specs

    def _extract_specs_from_text(self, soup):
        """Extract key-value pairs from text using patterns."""
        specs = {}
        text = soup.get_text()

        # Pattern: "Key: Value"
        pattern = r'([A-Za-z\s]+):\s*([^\n:]+)'
        matches = re.findall(pattern, text)

        for key, value in matches:
            key = key.strip()
            value = value.strip()
            # Filter out noise
            if len(key) > 2 and len(value) > 1 and len(key) < 50:
                # Look for spec-related keywords
                if any(kw in key.lower() for kw in ['voltage', 'pressure', 'temperature', 'material', 'size', 'weight', 'power', 'dimension']):
                    specs[key] = value

        return specs

    def _extract_images(self, soup):
        """Extract product images."""
        images = []
        img_selectors = [
            'img.product-image',
            '.product-gallery img',
            '[itemprop="image"]',
            'img[data-zoom]',
        ]

        for selector in img_selectors:
            imgs = soup.select(selector)
            for img in imgs:
                src = img.get('src') or img.get('data-src')
                if src:
                    url = self._make_absolute_url(src)
                    if url and url not in images:
                        images.append(url)

        return images

    def _find_datasheet(self, soup):
        """Find datasheet/PDF download link."""
        pdf_links = soup.find_all('a', href=re.compile(r'\.pdf$', re.I))
        for link in pdf_links:
            if any(kw in link.get_text().lower() for kw in ['datasheet', 'specification', 'technical', 'manual']):
                return self._make_absolute_url(link['href'])

        return None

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

    def scrape(self, competitor_url, product_name, max_products=5):
        """
        Main scraping workflow.
        """
        try:
            self.start_browser()

            # Navigate to site
            self.navigate_to_site(competitor_url)

            # Search
            search_success = self.smart_search(product_name)
            if not search_success:
                print("Could not perform search. Trying to navigate manually...")
                return []

            # Get product links
            product_urls = self.extract_product_links()

            if not product_urls:
                print("No product links found")
                return []

            # Check if first URL is a category page
            if product_urls and self.check_if_category_page(product_urls[0]):
                print("Found category pages. Navigating deeper...")
                # Navigate into first category
                deeper_urls = self.navigate_into_category(product_urls[0])
                if deeper_urls:
                    product_urls = deeper_urls

            # Limit products
            product_urls = product_urls[:max_products]
            print(f"Processing {len(product_urls)} products...")

            # Extract data
            products = []
            for i, url in enumerate(product_urls, 1):
                print(f"\n[{i}/{len(product_urls)}]", end=" ")
                product_data = self.extract_product_data(url)
                products.append(product_data)
                time.sleep(2)  # Be polite

            return products

        finally:
            self.close_browser()

    def save_results(self, products, filename):
        """Save results to JSON."""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(products, f, indent=2, ensure_ascii=False)
        print(f"\n✓ Saved {len(products)} products to {filename}")
