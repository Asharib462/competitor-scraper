"""
Base scraper class for all competitor scrapers.
Uses Playwright for browser automation to handle anti-bot measures.
"""
from abc import ABC, abstractmethod
from playwright.sync_api import sync_playwright, Page, Browser
import json
import time


class BaseScraper(ABC):
    """Base class for all competitor scrapers."""

    def __init__(self, headless=True):
        """
        Initialize scraper.

        Args:
            headless: Run browser in headless mode (no GUI)
        """
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.page = None

    def start_browser(self):
        """Start Playwright browser."""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)
        self.page = self.browser.new_page()
        # Set user agent to look like a real browser
        self.page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })

    def close_browser(self):
        """Close browser and cleanup."""
        if self.page:
            self.page.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    @abstractmethod
    def search_product(self, product_name):
        """
        Search for a product on the competitor's website.

        Args:
            product_name: Name of product to search for

        Returns:
            List of product URLs found
        """
        pass

    @abstractmethod
    def extract_product_data(self, product_url):
        """
        Extract all data from a product page.

        Args:
            product_url: URL of the product page

        Returns:
            Dictionary with product data
        """
        pass

    def scrape(self, product_name, max_products=10):
        """
        Main scraping workflow.

        Args:
            product_name: Product to search for
            max_products: Maximum number of products to scrape

        Returns:
            List of product dictionaries
        """
        try:
            self.start_browser()

            # Search for products
            print(f"Searching for '{product_name}'...")
            product_urls = self.search_product(product_name)
            print(f"Found {len(product_urls)} products")

            # Limit number of products
            product_urls = product_urls[:max_products]

            # Extract data from each product
            products = []
            for i, url in enumerate(product_urls, 1):
                print(f"Extracting data from product {i}/{len(product_urls)}...")
                try:
                    product_data = self.extract_product_data(url)
                    products.append(product_data)
                    time.sleep(1)  # Be polite, don't hammer the server
                except Exception as e:
                    print(f"Error extracting {url}: {e}")
                    continue

            return products

        finally:
            self.close_browser()

    def save_results(self, products, filename):
        """Save scraped products to JSON file."""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(products, f, indent=2, ensure_ascii=False)
        print(f"Saved {len(products)} products to {filename}")
