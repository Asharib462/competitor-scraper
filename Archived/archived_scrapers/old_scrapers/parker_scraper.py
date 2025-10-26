"""
Parker scraper implementation.
Handles navigation and data extraction from parker.com
"""
from .base_scraper import BaseScraper
import time


class ParkerScraper(BaseScraper):
    """Scraper for Parker website."""

    BASE_URL = "https://www.parker.com"

    def search_product(self, product_name):
        """Search for products on Parker's site."""
        print(f"Navigating to {self.BASE_URL}...")
        self.page.goto(self.BASE_URL, wait_until="load", timeout=60000)

        # Wait for page to fully load and JavaScript to initialize
        time.sleep(3)

        # Try to find search box - common selectors
        search_selectors = [
            'input[type="search"]',
            'input[placeholder*="Search" i]',
            'input[name="q"]',
            'input[name="search"]',
            '#search',
            '.search-input',
            '[aria-label*="search" i]'
        ]

        search_box = None
        for selector in search_selectors:
            try:
                search_box = self.page.wait_for_selector(selector, timeout=3000)
                if search_box:
                    print(f"Found search box with selector: {selector}")
                    break
            except:
                continue

        if not search_box:
            print("Could not find search box. Page structure:")
            print(self.page.content()[:500])  # Print first 500 chars to debug
            return []

        # Click search box first to activate it
        try:
            search_box.click()
            time.sleep(1)
        except:
            pass

        # Enter search term
        search_box.fill(product_name)
        time.sleep(1)

        # Submit search - try Enter key or find submit button
        try:
            search_box.press("Enter")
        except:
            # Try to find and click search button
            submit_selectors = [
                'button[type="submit"]',
                'button.search-button',
                '.search-submit',
                'input[type="submit"]'
            ]
            for selector in submit_selectors:
                try:
                    self.page.click(selector)
                    break
                except:
                    continue

        # Wait for search results to load
        time.sleep(5)  # Give it more time for results to appear
        # Don't wait for networkidle - modern SPAs often keep connections open

        # Extract product URLs from search results
        product_urls = self._extract_product_urls_from_results()

        return product_urls

    def _extract_product_urls_from_results(self):
        """Extract product URLs from search results page."""
        # Common patterns for product links
        link_selectors = [
            'a[href*="/product"]',
            'a[href*="/p/"]',
            '.product-link',
            '.product-title a',
            '[data-product-url]'
        ]

        urls = []
        for selector in link_selectors:
            try:
                elements = self.page.query_selector_all(selector)
                for elem in elements:
                    href = elem.get_attribute('href')
                    if href:
                        # Make absolute URL
                        if href.startswith('/'):
                            href = self.BASE_URL + href
                        if href not in urls:
                            urls.append(href)
            except:
                continue

        # If no specific product links found, try all links and filter
        if not urls:
            all_links = self.page.query_selector_all('a[href]')
            for link in all_links:
                href = link.get_attribute('href')
                if href and ('product' in href.lower() or '/p/' in href):
                    if href.startswith('/'):
                        href = self.BASE_URL + href
                    if href not in urls:
                        urls.append(href)

        return urls

    def extract_product_data(self, product_url):
        """Extract all data from a Parker product page."""
        self.page.goto(product_url, wait_until="load", timeout=60000)
        time.sleep(3)

        # Initialize product data dictionary
        product = {
            'source': 'Parker',
            'url': product_url,
            'specifications': {}
        }

        # Extract product name/title
        title_selectors = ['h1', '.product-title', '.product-name', '[data-product-name]']
        for selector in title_selectors:
            try:
                title = self.page.query_selector(selector)
                if title:
                    product['name'] = title.inner_text().strip()
                    break
            except:
                continue

        # Extract model number
        model_selectors = ['[data-model]', '.model-number', '.part-number', '.sku']
        for selector in model_selectors:
            try:
                model = self.page.query_selector(selector)
                if model:
                    product['model'] = model.inner_text().strip()
                    break
            except:
                continue

        # Extract description
        desc_selectors = ['.description', '.product-description', '[itemprop="description"]']
        for selector in desc_selectors:
            try:
                desc = self.page.query_selector(selector)
                if desc:
                    product['description'] = desc.inner_text().strip()
                    break
            except:
                continue

        # Extract specifications - this is the most important part
        product['specifications'] = self._extract_specifications()

        # Extract images
        product['images'] = self._extract_images()

        # Look for datasheet/PDF links
        datasheet = self._find_datasheet()
        if datasheet:
            product['datasheet_url'] = datasheet

        return product

    def _extract_specifications(self):
        """Extract all technical specifications from the page."""
        specs = {}

        # Look for specification tables
        table_selectors = [
            'table.specifications',
            'table.specs',
            '.specification-table',
            '[data-specifications]'
        ]

        for selector in table_selectors:
            try:
                tables = self.page.query_selector_all(selector)
                for table in tables:
                    rows = table.query_selector_all('tr')
                    for row in rows:
                        cells = row.query_selector_all('td, th')
                        if len(cells) >= 2:
                            key = cells[0].inner_text().strip()
                            value = cells[1].inner_text().strip()
                            if key and value:
                                specs[key] = value
            except:
                continue

        # Look for key-value pairs in divs/lists
        try:
            spec_items = self.page.query_selector_all('.spec-item, .specification, dt')
            for item in spec_items:
                text = item.inner_text().strip()
                if ':' in text:
                    parts = text.split(':', 1)
                    if len(parts) == 2:
                        specs[parts[0].strip()] = parts[1].strip()
        except:
            pass

        return specs

    def _extract_images(self):
        """Extract product images."""
        images = []
        img_selectors = [
            '.product-image img',
            '.product-gallery img',
            '[data-product-image]',
            'img[itemprop="image"]'
        ]

        for selector in img_selectors:
            try:
                imgs = self.page.query_selector_all(selector)
                for img in imgs:
                    src = img.get_attribute('src')
                    if src and src not in images:
                        if src.startswith('/'):
                            src = self.BASE_URL + src
                        images.append(src)
            except:
                continue

        return images

    def _find_datasheet(self):
        """Find datasheet/PDF download link."""
        pdf_selectors = [
            'a[href$=".pdf"]',
            'a[href*="datasheet"]',
            '.datasheet-link',
            '[data-datasheet]'
        ]

        for selector in pdf_selectors:
            try:
                link = self.page.query_selector(selector)
                if link:
                    href = link.get_attribute('href')
                    if href:
                        if href.startswith('/'):
                            href = self.BASE_URL + href
                        return href
            except:
                continue

        return None
