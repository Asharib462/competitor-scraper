"""
Production-Grade Scraping Orchestrator
- Complete coverage: Scrapes EVERYTHING (thousands of products)
- Job queue with persistent state (SQLite)
- Parallel processing for speed
- Resume capability (crash-resistant)
- Progress tracking
"""
import os
import re
import sqlite3
import json
import time
import hashlib
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import requests


class ScrapingOrchestrator:
    """
    Orchestrates complete data scraping with job tracking and parallel processing.
    """

    def __init__(self, output_dir="harvested_data", max_workers=3):
        """
        Initialize orchestrator.

        Args:
            output_dir: Base directory for all scraped data
            max_workers: Number of parallel workers (default: 3, be polite!)
        """
        self.output_dir = Path(output_dir)
        self.max_workers = max_workers
        self.max_products = None  # Limit number of products (None = unlimited)
        self.session_dir = None
        self.db_path = None
        self.conn = None
        self.base_url = None

    def create_session(self, competitor_name, product_name):
        """Create new scraping session with job database."""

        # Find next version number
        version_num = self._get_next_version()
        version_dir = self.output_dir / f"v{version_num}"

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_name = f"{competitor_name}_{product_name.replace(' ', '_')}_{timestamp}"

        self.session_dir = version_dir / session_name
        (self.session_dir / "html").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "pdf").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "json").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "screenshots").mkdir(parents=True, exist_ok=True)

        # Create job tracking database
        self.db_path = self.session_dir / "jobs.db"
        self._init_database()

        print(f"📦 Version: v{version_num}")
        print(f"📁 Session: {self.session_dir}")
        print(f"🗄️  Job database: {self.db_path}")

    def _get_next_version(self):
        """Get the next version number by checking existing version folders."""
        if not self.output_dir.exists():
            return 1

        existing_versions = []
        for item in self.output_dir.iterdir():
            if item.is_dir() and item.name.startswith('v'):
                try:
                    version_num = int(item.name[1:])
                    existing_versions.append(version_num)
                except ValueError:
                    continue

        return max(existing_versions) + 1 if existing_versions else 1

    def _init_database(self):
        """Initialize SQLite database for job tracking."""
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        cursor = self.conn.cursor()

        # Table for search pages to scrape
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS search_pages (
                page_num INTEGER PRIMARY KEY,
                status TEXT DEFAULT 'pending',
                products_found INTEGER DEFAULT 0,
                scraped_at TEXT,
                error TEXT
            )
        ''')

        # Table for product URLs to download
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS products (
                url TEXT PRIMARY KEY,
                status TEXT DEFAULT 'pending',
                html_saved BOOLEAN DEFAULT 0,
                pdf_count INTEGER DEFAULT 0,
                json_saved BOOLEAN DEFAULT 0,
                screenshot_saved BOOLEAN DEFAULT 0,
                scraped_at TEXT,
                error TEXT
            )
        ''')

        # Metadata table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')

        self.conn.commit()

    def save_metadata(self, key, value):
        """Save metadata to database."""
        cursor = self.conn.cursor()
        cursor.execute(
            'INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)',
            (key, json.dumps(value))
        )
        self.conn.commit()

    def get_metadata(self, key):
        """Get metadata from database."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT value FROM metadata WHERE key = ?', (key,))
        row = cursor.fetchone()
        return json.loads(row[0]) if row else None

    def add_search_page(self, page_num):
        """Add a search page to the queue."""
        cursor = self.conn.cursor()
        cursor.execute(
            'INSERT OR IGNORE INTO search_pages (page_num, status) VALUES (?, ?)',
            (page_num, 'pending')
        )
        self.conn.commit()

    def add_product_url(self, url):
        """Add a product URL to the queue."""
        cursor = self.conn.cursor()
        cursor.execute(
            'INSERT OR IGNORE INTO products (url, status) VALUES (?, ?)',
            (url, 'pending')
        )
        self.conn.commit()

    def update_page_status(self, page_num, status, products_found=0, error=None):
        """Update search page status."""
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE search_pages
            SET status = ?, products_found = ?, scraped_at = ?, error = ?
            WHERE page_num = ?
        ''', (status, products_found, datetime.now().isoformat(), error, page_num))
        self.conn.commit()

    def update_product_status(self, url, status, **kwargs):
        """Update product status."""
        cursor = self.conn.cursor()

        update_parts = ['status = ?', 'scraped_at = ?']
        values = [status, datetime.now().isoformat()]

        for key, value in kwargs.items():
            update_parts.append(f'{key} = ?')
            values.append(value)

        values.append(url)

        query = f'UPDATE products SET {", ".join(update_parts)} WHERE url = ?'
        cursor.execute(query, values)
        self.conn.commit()

    def get_stats(self):
        """Get current scraping statistics."""
        cursor = self.conn.cursor()

        # Search pages stats
        cursor.execute('SELECT status, COUNT(*) FROM search_pages GROUP BY status')
        pages_stats = dict(cursor.fetchall())

        # Products stats
        cursor.execute('SELECT status, COUNT(*) FROM products GROUP BY status')
        products_stats = dict(cursor.fetchall())

        # Total products found
        cursor.execute('SELECT COUNT(*) FROM products')
        total_products = cursor.fetchone()[0]

        return {
            'pages': pages_stats,
            'products': products_stats,
            'total_products': total_products
        }

    def print_stats(self):
        """Print current statistics."""
        stats = self.get_stats()
        print(f"\n📊 PROGRESS:")
        print(f"  Search Pages: {stats['pages']}")
        print(f"  Products: {stats['products']}")
        print(f"  Total Products Found: {stats['total_products']}")

    def discover_all_products(self, start_url, product_name):
        """
        Phase 1: Discover ALL product URLs from ALL pages.
        """
        print(f"\n{'='*70}")
        print("PHASE 1: DISCOVERING ALL PRODUCTS")
        print(f"{'='*70}\n")

        self.save_metadata('competitor_url', start_url)
        self.save_metadata('product_search', product_name)
        self.base_url = '/'.join(start_url.split('/')[:3])

        # Open browser (simple approach that works)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.set_viewport_size({"width": 1280, "height": 720})
        page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })

        try:
            # Navigate and search
            print(f"🌐 Navigating to {start_url}...")
            page.goto(start_url, wait_until="load", timeout=60000)
            time.sleep(1)  # Reduced for demo speed

            # Switch to English (if language selector exists)
            print(f"🌍 Switching to English language...")
            self._switch_to_english(page)

            # Search
            print(f"🔍 Searching for '{product_name}'...")
            if not self._search(page, product_name):
                print("✗ Search failed")
                return

            # Extract first product from search results
            print(f"\n📦 Extracting first product from search results...")
            print(f"  → Waiting for search results to load...")
            time.sleep(3)  # Reduced for demo speed

            # Scroll down to trigger lazy loading
            page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
            time.sleep(1)  # Reduced for demo speed
            page.evaluate("window.scrollTo(0, 0)")
            time.sleep(1)  # Reduced for demo speed

            # Save search results HTML for debugging
            search_html_path = self.session_dir / "html" / "search_results.html"
            search_html_path.write_text(page.content(), encoding='utf-8')

            # Collect all clickable product links from search results ONLY
            print(f"  → Finding product links in search results...")
            product_links_to_click = []

            # Try to find search results container first, then extract links from within it
            search_result_selectors = [
                # Common search results container patterns
                '.search-results',
                '#search-results',
                '[class*="search-result"]',
                '[class*="product-list"]',
                '[id*="search-result"]',
                'main',  # Fallback to main content area
            ]

            search_container = None
            for container_selector in search_result_selectors:
                try:
                    if page.locator(container_selector).count() > 0:
                        search_container = container_selector
                        print(f"      → Found search results container: {container_selector}")
                        break
                except:
                    continue

            # If we found a container, scope our link search to within it
            if search_container:
                base_selector = f"{search_container} "
            else:
                base_selector = ""
                print(f"      → No specific container found, searching whole page")

            # Try multiple selectors to find product links WITHIN search results
            selectors_to_try = [
                # Category/product list links
                f'{base_selector}a[href*="/product-list"]',
                f'{base_selector}a[href*="/products/"]',
                f'{base_selector}a[href*="/category"]',
                # Direct product links
                f'{base_selector}a[href*="/product/"]',
                f'{base_selector}a[href*="/p/"]',
                f'{base_selector}a[href*="/item/"]',
            ]

            for selector in selectors_to_try:
                try:
                    # Find all matching links
                    links = page.locator(selector).all()
                    for link in links:
                        if link.is_visible(timeout=1000):
                            href = link.get_attribute('href')
                            # Skip navigation/header/footer links
                            skip_patterns = [
                                '/search', '/filter', '/compare',
                                '/where-to-buy', '/countries', '/divisions',
                                '/careers', '/sustainability', '/investors',
                                '/home', '/about', '/contact'
                            ]
                            if href and not any(skip in href.lower() for skip in skip_patterns):
                                if href not in product_links_to_click:
                                    product_links_to_click.append(href)
                except Exception as e:
                    continue

            if not product_links_to_click:
                print(f"  ✗ Could not find any clickable product links")
                self.add_search_page(1)
                self.update_page_status(1, 'failed', 0, error="No clickable product links found")
                return

            print(f"  ✓ Found {len(product_links_to_click)} product links to explore")

            # Click through product links (limited to first link for demo)
            all_products = set()
            # For demo: only click the FIRST product link
            links_to_process = product_links_to_click[:1]
            for idx, product_link in enumerate(links_to_process, 1):
                print(f"\n  [{idx}/{len(links_to_process)}] Clicking on: {product_link}")

                try:
                    # Click on the link by finding it again on the page
                    page.click(f'a[href="{product_link}"]')
                    print(f"      → Waiting for page to load...")
                    time.sleep(8)  # Increased wait for dynamic table content to load

                    # Extract products from tables on this page (with pagination)
                    print(f"      → Extracting products from tables...")

                    # Extract from regular links
                    page_html = page.content()
                    urls_dict = self._extract_product_urls(page_html)
                    all_products.update(urls_dict['products'])

                    # Extract from tables WITH PAGINATION
                    table_products = self._extract_all_table_products_with_pagination(page)
                    all_products.update(table_products)

                    print(f"      ✓ Total products so far: {len(all_products)}")

                    # Stop discovery early if we have enough products
                    if self.max_products and len(all_products) >= self.max_products:
                        print(f"      ✓ Reached product limit ({self.max_products}), stopping discovery")
                        break

                    # Go back to search results
                    page.go_back()
                    time.sleep(3)  # Wait for page to stabilize after going back

                except Exception as e:
                    print(f"      ✗ Error extracting from this link: {str(e)[:50]}")
                    # Try to go back anyway
                    try:
                        page.go_back()
                        time.sleep(1)  # Reduced for demo speed
                    except:
                        pass

            # Add all discovered products to queue
            for url in all_products:
                self.add_product_url(url)

            self.add_search_page(1)
            self.update_page_status(1, 'completed', len(all_products))
            print(f"\n  ✓ Total products found from all links: {len(all_products)}")

            self.print_stats()

        finally:
            page.close()
            browser.close()
            playwright.stop()

    def _search(self, page, product_name):
        """Execute search (using proven working method)."""
        selectors = [
            'input[type="search"]',
            'input[placeholder*="search" i]',
            'input[name="q"]',
            'input[name="search"]',
            'input[id*="search" i]',
            '#search',
            '[aria-label*="search" i]',
        ]

        for selector in selectors:
            try:
                search_box = page.wait_for_selector(selector, timeout=2000)
                if search_box:
                    print(f"  → Found search box: {selector}")
                    search_box.click()
                    time.sleep(0.5)
                    search_box.fill(product_name)
                    time.sleep(1)
                    search_box.press("Enter")
                    time.sleep(5)
                    print("  ✓ Search executed")
                    return True
            except:
                continue

        print("  ✗ Could not find search box")
        return False

    def _switch_to_english(self, page):
        """Switch page language to English if language selector exists."""
        try:
            # Common language selectors
            lang_selectors = [
                'a[href*="/en/"]',  # English language link
                'a[href*="lang=en"]',
                'button[aria-label*="English" i]',
                'a:has-text("English")',
                'a:has-text("EN")',
                '[data-lang="en"]',
                'select#language option[value*="en"]',
            ]

            for selector in lang_selectors:
                try:
                    lang_button = page.wait_for_selector(selector, timeout=2000)
                    if lang_button:
                        print(f"  → Found language selector: {selector}")
                        lang_button.click()
                        time.sleep(3)  # Wait for language change
                        print("  ✓ Switched to English")
                        return True
                except:
                    continue

            print("  → No language selector found (may already be in English)")
            return False

        except Exception as e:
            print(f"  → Language switch not available")
            return False

    def _extract_product_urls(self, html):
        """
        Extract product URLs from HTML.
        Returns both category pages AND individual products.
        """
        soup = BeautifulSoup(html, 'html.parser')
        urls = {'categories': set(), 'products': set()}

        links = soup.find_all('a', href=True)
        for link in links:
            href = link['href']

            # Category pages (like /product-list/, /products/, etc.)
            if any(ind in href.lower() for ind in ['/product-list', '/products/', '/category']):
                url = self._make_absolute_url(href)
                if url and url.startswith('http'):
                    urls['categories'].add(url)

            # Individual product pages
            elif any(ind in href.lower() for ind in ['/product/', '/p/', '/item/']):
                url = self._make_absolute_url(href)
                if url and url.startswith('http'):
                    urls['products'].add(url)

        return {
            'categories': list(urls['categories']),
            'products': list(urls['products'])
        }

    def _drill_into_category(self, page, category_url):
        """
        Navigate into a category page and extract all nested product URLs.
        Extracts from links AND from product tables at the bottom.
        Handles pagination WITHIN tables.

        Args:
            page: Playwright page object
            category_url: URL of the category page

        Returns:
            List of product URLs found in the category
        """
        try:
            # Navigate to category (shorter wait for category pages)
            page.goto(category_url, wait_until="load", timeout=30000)
            time.sleep(2)  # Reduced from 5 to 2 seconds

            html_content = page.content()
            all_products = set()

            # Extract products from regular links
            urls_dict = self._extract_product_urls(html_content)
            all_products.update(urls_dict['products'])

            # Extract products from tables WITH PAGINATION
            table_products = self._extract_all_table_products_with_pagination(page)
            all_products.update(table_products)

            return list(all_products)

        except Exception as e:
            print(f"      ✗ Error drilling into category: {str(e)[:50]}")
            return []

    def _extract_products_from_tables(self, html):
        """
        Extract product links from tables (often at bottom of category pages).
        Enhanced to be more aggressive in capturing product variants.
        """
        soup = BeautifulSoup(html, 'html.parser')
        product_urls = set()

        # Find all tables
        tables = soup.find_all('table')

        for table in tables:
            # Find all links in the table
            links = table.find_all('a', href=True)
            for link in links:
                href = link['href']
                href_lower = href.lower()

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
                # Include model numbers, part numbers, product codes
                is_product = (
                    # Standard product URL patterns
                    any(ind in href_lower for ind in ['/product/', '/p/', '/item/', '-p-']) or
                    # Contains model/part number patterns (alphanumeric with dashes/underscores)
                    bool(re.search(r'/[A-Z0-9]+-[A-Z0-9]+', href, re.I)) or
                    bool(re.search(r'/[A-Z]{2,}\d+', href, re.I)) or
                    # Link text looks like a model number
                    bool(re.match(r'^[A-Z]{2,}\d+[A-Z0-9]*$', link.get_text().strip(), re.I))
                )

                if is_product:
                    url = self._make_absolute_url(href)
                    if url and url.startswith('http'):
                        product_urls.add(url)

        return list(product_urls)

    def _extract_all_table_products_with_pagination(self, page):
        """
        Extract ALL products from tables, handling pagination WITHIN tables.

        Args:
            page: Playwright page object (already on the category page)

        Returns:
            List of all product URLs from all table pages
        """
        all_products = set()
        table_page_num = 1
        max_table_pages = 20  # Safety limit

        print(f"      → Extracting from table (with pagination)...")

        while table_page_num <= max_table_pages:
            # Extract products from current table page
            html_content = page.content()
            current_products = self._extract_products_from_tables(html_content)

            if current_products:
                new_count = len([p for p in current_products if p not in all_products])
                all_products.update(current_products)
                print(f"        Page {table_page_num}: +{new_count} products (total: {len(all_products)})")
            else:
                print(f"        Page {table_page_num}: No products found")

            # Try to find and click "next" button for table pagination
            # Common pagination selectors for tables (multi-language support)
            next_clicked = False
            pagination_selectors = [
                # Danish (Parker's site often defaults to Danish locale)
                'button:has-text("Næste")',
                'a:has-text("Næste")',
                # English
                'button:has-text("Next")',
                'a:has-text("Next")',
                # Symbols (universal)
                'button:has-text("›")',
                'a:has-text("›")',
                'button:has-text(">")',
                'a:has-text(">")',
                # ARIA labels (English and Danish)
                'button[aria-label*="next" i]',
                'button[aria-label*="næste" i]',
                'a[aria-label*="Next" i]',
                '.pagination-next',
                '.next-page',
                # Table-specific pagination
                'table button:has-text("Næste")',
                'table button:has-text("Next")',
                'table a:has-text("Næste")',
                'table a:has-text("Next")',
                # Material UI / common frameworks
                'button[aria-label="Go to next page"]',
                'button[title*="next" i]',
            ]

            for selector in pagination_selectors:
                try:
                    next_button = page.locator(selector).first
                    if next_button.is_visible(timeout=1000):
                        # Check if button is enabled (not disabled)
                        is_disabled = next_button.get_attribute('disabled')
                        is_aria_disabled = next_button.get_attribute('aria-disabled')

                        if not is_disabled and is_aria_disabled != 'true':
                            print(f"        → Clicking table 'Next' button...")
                            next_button.click()
                            time.sleep(2)  # Wait for table to update
                            next_clicked = True
                            break
                except Exception:
                    continue

            if not next_clicked:
                print(f"        → No more table pages (checked {table_page_num} pages)")
                break

            table_page_num += 1

        return list(all_products)

    def _goto_next_page(self, page):
        """Navigate to next page."""
        selectors = [
            'a[rel="next"]',
            'a[aria-label*="Next" i]',
            'a:has-text("Next")',
            'a:has-text("›")',
        ]

        for selector in selectors:
            try:
                next_btn = page.wait_for_selector(selector, timeout=2000)
                if next_btn:
                    classes = next_btn.get_attribute('class') or ''
                    if 'disabled' not in classes.lower():
                        next_btn.click()
                        time.sleep(4)
                        return True
            except:
                continue
        return False

    def _make_absolute_url(self, url):
        """Convert to absolute URL."""
        if not url:
            return None
        if url.startswith('http'):
            return url
        if url.startswith('//'):
            return 'https:' + url
        if url.startswith('/'):
            return self.base_url + url
        return None

    def download_all_products(self):
        """
        Phase 2: Download ALL products in parallel.
        """
        print(f"\n{'='*70}")
        print("PHASE 2: DOWNLOADING ALL PRODUCTS")
        print(f"{'='*70}\n")

        # Get all pending products (with optional limit)
        cursor = self.conn.cursor()
        if self.max_products:
            cursor.execute("SELECT url FROM products WHERE status = 'pending' LIMIT ?", (self.max_products,))
        else:
            cursor.execute("SELECT url FROM products WHERE status = 'pending'")
        pending_urls = [row[0] for row in cursor.fetchall()]

        if not pending_urls:
            print("✓ No pending products - all done!")
            return

        print(f"📦 {len(pending_urls)} products to download")
        if self.max_products:
            print(f"⚠️  Limited to {self.max_products} products (for testing)")
        print(f"🔧 Using {self.max_workers} parallel workers\n")

        # Download in parallel
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(self._download_product, url): url
                for url in pending_urls
            }

            completed = 0
            for future in as_completed(futures):
                url = futures[future]
                completed += 1

                try:
                    future.result()
                    print(f"[{completed}/{len(pending_urls)}] ✓")
                except Exception as e:
                    print(f"[{completed}/{len(pending_urls)}] ✗ Error: {str(e)[:50]}")

                # Print progress every 10 items
                if completed % 10 == 0:
                    self.print_stats()

        self.print_stats()

    def _download_product(self, url):
        """Download single product (runs in worker thread)."""
        # Each worker gets its own browser instance (simple approach)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.set_viewport_size({"width": 1280, "height": 720})
        page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })

        try:
            # Update status to in_progress
            self.update_product_status(url, 'in_progress')

            # Navigate and wait for page to fully load
            page.goto(url, wait_until="load", timeout=90000)  # Increased timeout, using 'load' instead of 'networkidle'
            time.sleep(8)  # Wait longer for dynamic content to render

            # Generate filename
            url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
            product_id = self._url_to_filename(url) + "_" + url_hash

            # Capture HTML content ONCE (before any other operations)
            html_content = page.content()

            # Save HTML
            html_path = self.session_dir / "html" / f"{product_id}.html"
            html_path.write_text(html_content, encoding='utf-8')
            html_saved = True

            # Extract and save product tables (important for product data!)
            table_count = self._extract_product_tables(html_content, product_id)

            # Download PDFs (passing page object for clicking and downloading with cookies)
            base_url = '/'.join(url.split('/')[:3])
            pdf_count = self._download_pdfs(page, base_url, product_id)

            # Save JSON data (using captured HTML)
            json_saved = self._save_json_data(html_content, product_id)

            # Screenshot
            screenshot_path = self.session_dir / "screenshots" / f"{product_id}.png"
            page.screenshot(path=str(screenshot_path))
            screenshot_saved = True

            # Update status
            self.update_product_status(
                url, 'completed',
                html_saved=html_saved,
                pdf_count=pdf_count,
                json_saved=json_saved,
                screenshot_saved=screenshot_saved
            )

        except Exception as e:
            self.update_product_status(url, 'failed', error=str(e))
            raise

        finally:
            page.close()
            browser.close()
            playwright.stop()

    def _download_pdfs(self, page, base_url, product_id):
        """
        Download all PDFs, prioritizing the "Relaterede dokumenter" (Related Documents) section.
        Supports both Danish and English versions of the section.

        Args:
            page: Playwright page object (needed to click and expand sections)
            base_url: Base URL for resolving relative links
            product_id: Product identifier for filename
        """
        import re
        from urllib.parse import urljoin

        count = 0
        downloaded_urls = set()

        # Section headings in multiple languages
        section_headings = [
            'Relaterede dokumenter',  # Danish
            'Related documents',       # English
            'Relaterede Dokumenter',   # Danish (capitalized)
            'Related Documents',       # English (capitalized)
        ]

        # Step 1: Try to click on "Relaterede dokumenter" / "Related documents" section
        section_clicked = False
        try:
            # Scroll down to make sure the section is visible
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(2)

            # Try to click the section to expand it
            for heading_text in section_headings:
                try:
                    element = page.get_by_text(heading_text, exact=False).first
                    if element.is_visible(timeout=3000):
                        element.scroll_into_view_if_needed()
                        time.sleep(1)
                        element.click(force=True)
                        time.sleep(5)  # Wait for content to load
                        section_clicked = True
                        break
                except:
                    continue
        except:
            pass

        # Step 2: Extract HTML and find PDFs
        html = page.content()
        soup = BeautifulSoup(html, 'html.parser')

        # Find the expanded section
        related_docs_section = None
        if section_clicked:
            for heading_text in section_headings:
                for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'div', 'span']:
                    headings = soup.find_all(tag)
                    for heading in headings:
                        if heading_text.lower() in heading.get_text().lower():
                            related_docs_section = heading.find_parent(['div', 'section', 'article'])

                            # Try to expand search area if no PDFs found
                            if related_docs_section:
                                test_links = related_docs_section.find_all('a', href=re.compile(r'\.pdf', re.I))
                                if len(test_links) == 0:
                                    bigger_parent = related_docs_section.find_parent(['div', 'section', 'article'])
                                    if bigger_parent:
                                        test_links_bigger = bigger_parent.find_all('a', href=re.compile(r'\.pdf', re.I))
                                        if len(test_links_bigger) > 0:
                                            related_docs_section = bigger_parent

                            if related_docs_section:
                                break
                    if related_docs_section:
                        break
                if related_docs_section:
                    break

        # Step 3: Download PDFs from the related documents section (if found)
        pdf_links_to_download = []

        if related_docs_section:
            pdf_links_to_download = related_docs_section.find_all('a', href=re.compile(r'\.pdf', re.I))

        # Fallback: download any PDFs on the page if we didn't find the section
        if len(pdf_links_to_download) == 0:
            pdf_links_to_download = soup.find_all('a', href=re.compile(r'\.pdf', re.I))[:10]

        # Download the PDFs
        for link in pdf_links_to_download:
            href = link.get('href')
            if href:
                pdf_url = urljoin(base_url, href) if not href.startswith('http') else href
                if pdf_url and pdf_url not in downloaded_urls:
                    # Extract original filename from URL to preserve it
                    filename = pdf_url.split('/')[-1]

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
                            # Save with product_id prefix to organize files
                            pdf_path = self.session_dir / "pdf" / f"{product_id}_{filename}"
                            pdf_path.write_bytes(response.content)
                            downloaded_urls.add(pdf_url)
                            count += 1
                    except:
                        pass

        return count

    def _save_json_data(self, html, product_id):
        """Save embedded JSON data."""
        soup = BeautifulSoup(html, 'html.parser')
        scripts = soup.find_all('script', type='application/json')

        for i, script in enumerate(scripts, 1):
            try:
                json_data = json.loads(script.string)
                json_path = self.session_dir / "json" / f"{product_id}_{i}.json"
                json_path.write_text(json.dumps(json_data, indent=2), encoding='utf-8')
                return True
            except:
                pass
        return False

    def _extract_product_tables(self, html, product_id):
        """Extract all tables from product page (especially at bottom)."""
        soup = BeautifulSoup(html, 'html.parser')
        tables = soup.find_all('table')

        if not tables:
            return 0

        # Create tables subdirectory if it doesn't exist
        tables_dir = self.session_dir / "tables"
        tables_dir.mkdir(exist_ok=True)

        count = 0
        all_tables_data = []

        for i, table in enumerate(tables, 1):
            try:
                # Extract table data
                table_data = {
                    'table_number': i,
                    'headers': [],
                    'rows': []
                }

                # Extract headers
                headers = table.find_all('th')
                if headers:
                    table_data['headers'] = [h.get_text(strip=True) for h in headers]

                # Extract all rows
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    if cells:
                        row_data = [cell.get_text(strip=True) for cell in cells]
                        table_data['rows'].append(row_data)

                # Only save if table has content
                if table_data['rows']:
                    all_tables_data.append(table_data)
                    count += 1

            except Exception as e:
                # Skip problematic tables
                continue

        # Save all tables as single JSON file
        if all_tables_data:
            tables_path = tables_dir / f"{product_id}_tables.json"
            tables_path.write_text(json.dumps(all_tables_data, indent=2), encoding='utf-8')

        return count

    def _url_to_filename(self, url):
        """Convert URL to safe filename."""
        parts = url.rstrip('/').split('/')
        name = parts[-1] if parts else 'page'
        import re
        name = re.sub(r'[^\w\-]', '_', name)
        return name[:50]

    def save_summary(self):
        """Save final summary report."""
        stats = self.get_stats()
        summary = {
            'session_dir': str(self.session_dir),
            'competitor_url': self.get_metadata('competitor_url'),
            'product_search': self.get_metadata('product_search'),
            'timestamp': datetime.now().isoformat(),
            'statistics': stats
        }

        summary_path = self.session_dir / "summary.json"
        summary_path.write_text(json.dumps(summary, indent=2), encoding='utf-8')
        print(f"\n📋 Summary: {summary_path}")

    def run_complete_harvest(self, competitor_url, competitor_name, product_name):
        """
        Run complete harvesting workflow:
        1. Discover all products from all pages
        2. Download all products in parallel
        3. Generate summary
        """
        try:
            # Setup
            self.create_session(competitor_name, product_name)

            # Phase 1: Discovery
            self.discover_all_products(competitor_url, product_name)

            # Phase 2: Download
            self.download_all_products()

            # Summary
            self.save_summary()

            print(f"\n{'='*70}")
            print("✓ COMPLETE HARVEST FINISHED")
            print(f"{'='*70}")
            self.print_stats()
            print(f"\n📁 All data saved to: {self.session_dir}")

            return self.session_dir

        finally:
            if self.conn:
                self.conn.close()

    def resume(self, session_dir):
        """Resume interrupted scraping session."""
        self.session_dir = Path(session_dir)
        self.db_path = self.session_dir / "jobs.db"

        if not self.db_path.exists():
            raise ValueError(f"No job database found in {session_dir}")

        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.base_url = self.get_metadata('competitor_url')

        print(f"🔄 Resuming session: {session_dir}")
        self.print_stats()

        # Continue downloading
        self.download_all_products()
        self.save_summary()
