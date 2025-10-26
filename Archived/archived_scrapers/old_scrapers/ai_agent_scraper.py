"""
AI Agent Scraper - Uses Claude API with vision to autonomously scrape any website.
Handles JSON, HTML, PDF, and other data formats intelligently.
"""
import os
import base64
import json
import re
import time
from anthropic import Anthropic
from playwright.sync_api import sync_playwright, Page
from bs4 import BeautifulSoup
import requests


class AIAgentScraper:
    """
    AI-powered scraper that can navigate any website autonomously.
    Uses Claude's vision to understand pages and make navigation decisions.
    """

    def __init__(self, api_key=None, headless=True):
        """
        Initialize AI agent scraper.

        Args:
            api_key: Anthropic API key (or set ANTHROPIC_API_KEY env var)
            headless: Run browser in headless mode
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable or api_key parameter required")

        self.client = Anthropic(api_key=self.api_key)
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.page = None

    def start_browser(self):
        """Start Playwright browser."""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)
        self.page = self.browser.new_page()
        self.page.set_viewport_size({"width": 1280, "height": 720})

    def close_browser(self):
        """Close browser and cleanup."""
        if self.page:
            self.page.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def take_screenshot(self):
        """Take screenshot and return base64 encoded image."""
        screenshot_bytes = self.page.screenshot()
        return base64.b64encode(screenshot_bytes).decode('utf-8')

    def ask_claude_with_vision(self, prompt, screenshot_base64):
        """
        Ask Claude a question about the current page with screenshot.

        Args:
            prompt: Question to ask Claude
            screenshot_base64: Base64 encoded screenshot

        Returns:
            Claude's response text
        """
        message = self.client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2048,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": screenshot_base64
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }]
        )
        return message.content[0].text

    def ask_claude_text(self, prompt):
        """Ask Claude a text-only question."""
        message = self.client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=4096,
            messages=[{
                "role": "user",
                "content": prompt
            }]
        )
        return message.content[0].text

    def navigate_to_site(self, url):
        """Navigate to competitor website."""
        print(f"Navigating to {url}...")
        self.page.goto(url, wait_until="load", timeout=60000)
        time.sleep(3)  # Let JavaScript load

    def find_and_search(self, product_name):
        """
        Use AI to find search box and search for product.

        Returns:
            List of product URLs found
        """
        print(f"AI Agent: Looking for search functionality...")
        screenshot = self.take_screenshot()

        # Ask Claude how to search on this page
        prompt = f"""
        I need to search for "{product_name}" on this website.

        Please analyze this page and tell me:
        1. Is there a search box visible? If yes, describe its location and any identifying features (placeholder text, label, etc.)
        2. What CSS selector or text should I look for to find it? Give me the most specific selector.
        3. If no search box, how else can I find products on this site? (navigation menu, categories, etc.)

        Respond in JSON format:
        {{
            "search_box_found": true/false,
            "selector": "css selector here" or null,
            "search_method": "search_box" or "navigation",
            "instructions": "step by step what to do"
        }}
        """

        response = self.ask_claude_with_vision(prompt, screenshot)
        print(f"AI Response: {response}")

        # Parse Claude's response
        try:
            # Extract JSON from response (Claude might wrap it in markdown)
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                guidance = json.loads(json_match.group())
            else:
                # Fallback: try to search manually
                print("Could not parse AI response, using fallback search...")
                return self._fallback_search(product_name)
        except:
            return self._fallback_search(product_name)

        # Execute search based on AI guidance
        if guidance.get("search_box_found"):
            selector = guidance.get("selector")
            if selector:
                try:
                    search_box = self.page.wait_for_selector(selector, timeout=5000)
                    search_box.click()
                    time.sleep(1)
                    search_box.fill(product_name)
                    search_box.press("Enter")
                    time.sleep(5)
                    print("Search executed successfully!")
                except Exception as e:
                    print(f"Error executing search: {e}")
                    return self._fallback_search(product_name)
            else:
                return self._fallback_search(product_name)
        else:
            print("No search box found. AI suggests: ", guidance.get("instructions"))
            return []

        # Get product URLs from search results
        return self.extract_product_links()

    def extract_product_links(self):
        """Use AI to identify product links on current page."""
        print("AI Agent: Extracting product links...")
        screenshot = self.take_screenshot()

        prompt = """
        This is a search results page. Please identify all product links visible.

        Look for:
        - Links to individual product pages
        - Product names/titles that are clickable
        - Avoid category pages, filter links, pagination

        Respond with a JSON array of CSS selectors that point to product links:
        ["selector1", "selector2", ...]

        If you can't find specific selectors, describe the pattern I should look for.
        """

        response = self.ask_claude_with_vision(prompt, screenshot)
        print(f"AI found product link patterns: {response}")

        # Try to extract links using AI guidance
        page_html = self.page.content()
        urls = self._extract_urls_from_html(page_html, response)

        print(f"Extracted {len(urls)} product URLs")
        return urls

    def _extract_urls_from_html(self, html, ai_guidance):
        """Extract URLs from HTML using AI guidance."""
        soup = BeautifulSoup(html, 'html.parser')
        urls = []

        # Try to parse selectors from AI response
        try:
            json_match = re.search(r'\[.*\]', ai_guidance, re.DOTALL)
            if json_match:
                selectors = json.loads(json_match.group())
                for selector in selectors:
                    links = soup.select(selector)
                    for link in links:
                        href = link.get('href')
                        if href:
                            if href.startswith('/'):
                                href = self.page.url.split('/')[0] + '//' + self.page.url.split('/')[2] + href
                            if href not in urls and href.startswith('http'):
                                urls.append(href)
        except:
            pass

        # Fallback: find links with 'product' in URL
        if not urls:
            all_links = soup.find_all('a', href=True)
            for link in all_links:
                href = link['href']
                if 'product' in href.lower() or '/p/' in href:
                    if href.startswith('/'):
                        href = self.page.url.split('/')[0] + '//' + self.page.url.split('/')[2] + href
                    if href not in urls and href.startswith('http'):
                        urls.append(href)

        return urls

    def extract_product_data(self, product_url):
        """
        Extract all data from a product page using AI.
        Handles JSON, HTML, PDF, and other formats.
        """
        print(f"AI Agent: Extracting data from {product_url}")

        # Navigate to product page
        self.page.goto(product_url, wait_until="load", timeout=60000)
        time.sleep(3)

        # Detect data format
        content_type = self.page.evaluate("() => document.contentType")
        print(f"Content type: {content_type}")

        if 'json' in content_type:
            return self._extract_from_json(product_url)
        elif 'pdf' in content_type:
            return self._extract_from_pdf(product_url)
        else:
            return self._extract_from_html(product_url)

    def _extract_from_json(self, url):
        """Extract data from JSON response."""
        content = self.page.content()
        try:
            data = json.loads(content)
            return {
                'source': 'JSON',
                'url': url,
                'raw_data': data,
                'specifications': data
            }
        except:
            return {'source': 'JSON', 'url': url, 'error': 'Failed to parse JSON'}

    def _extract_from_pdf(self, url):
        """Extract data from PDF."""
        # Download PDF and parse
        response = requests.get(url)
        # TODO: Parse PDF with PyPDF2
        return {
            'source': 'PDF',
            'url': url,
            'note': 'PDF parsing not yet implemented'
        }

    def _extract_from_html(self, url):
        """Extract data from HTML using AI vision."""
        screenshot = self.take_screenshot()
        page_html = self.page.content()

        # Ask AI to extract product information
        prompt = """
        This is a product page. Please extract ALL product information and specifications.

        Look for:
        - Product name/title
        - Model number / Part number / SKU
        - Description
        - Technical specifications (voltage, pressure, temperature, dimensions, material, etc.)
        - Images
        - Datasheet/PDF links
        - Price (if visible)

        Return a JSON object with this structure:
        {
            "name": "product name",
            "model": "model number",
            "description": "description",
            "specifications": {
                "spec_name": "spec_value",
                ...
            },
            "images": ["url1", "url2"],
            "datasheet_url": "url or null"
        }

        Extract as much detail as possible. For specifications, preserve exact values and units.
        """

        response = self.ask_claude_with_vision(prompt, screenshot)

        try:
            # Parse JSON from AI response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                product_data = json.loads(json_match.group())
                product_data['source'] = 'HTML (AI extracted)'
                product_data['url'] = url
                return product_data
        except Exception as e:
            print(f"Error parsing AI response: {e}")

        # Fallback: return raw HTML for manual parsing
        return {
            'source': 'HTML',
            'url': url,
            'raw_html': page_html[:1000],  # First 1000 chars
            'ai_response': response
        }

    def _fallback_search(self, product_name):
        """Fallback search method using common selectors."""
        selectors = ['input[type="search"]', 'input[name="q"]', '#search']
        for selector in selectors:
            try:
                search_box = self.page.wait_for_selector(selector, timeout=3000)
                search_box.fill(product_name)
                search_box.press("Enter")
                time.sleep(5)
                return self.extract_product_links()
            except:
                continue
        return []

    def scrape(self, competitor_url, product_name, max_products=5):
        """
        Main scraping workflow.

        Args:
            competitor_url: Website URL
            product_name: Product to search for
            max_products: Maximum products to scrape

        Returns:
            List of product data dictionaries
        """
        try:
            self.start_browser()

            # Navigate to site
            self.navigate_to_site(competitor_url)

            # Search for product
            product_urls = self.find_and_search(product_name)

            if not product_urls:
                print("No products found")
                return []

            # Limit number of products
            product_urls = product_urls[:max_products]

            # Extract data from each product
            products = []
            for i, url in enumerate(product_urls, 1):
                print(f"\n[{i}/{len(product_urls)}] Processing product...")
                try:
                    product_data = self.extract_product_data(url)
                    products.append(product_data)
                    time.sleep(2)  # Be polite
                except Exception as e:
                    print(f"Error extracting {url}: {e}")
                    continue

            return products

        finally:
            self.close_browser()

    def save_results(self, products, filename):
        """Save results to JSON file."""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(products, f, indent=2, ensure_ascii=False)
        print(f"\nSaved {len(products)} products to {filename}")
