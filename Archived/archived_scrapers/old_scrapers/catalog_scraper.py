"""
Catalog-Based Scraper - No search, direct catalog navigation
Filters by category keywords (e.g., refrigeration, AC)
"""
import os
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


class CatalogScraper:
    """
    Scrapes from product catalogs directly (no search).
    Filters categories by keywords.
    """

    def __init__(self, output_dir="harvested_data", max_workers=3):
        self.output_dir = Path(output_dir)
        self.max_workers = max_workers
        self.max_products = None
        self.session_dir = None
        self.db_path = None
        self.conn = None
        self.base_url = None

    def _get_next_version(self):
        """Get next version number."""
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

    def create_session(self, competitor_name, product_category):
        """Create new scraping session."""
        version_num = self._get_next_version()
        version_dir = self.output_dir / f"v{version_num}"

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_name = f"{competitor_name}_{product_category}_{timestamp}"

        self.session_dir = version_dir / session_name
        (self.session_dir / "html").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "pdf").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "json").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "screenshots").mkdir(parents=True, exist_ok=True)
        (self.session_dir / "tables").mkdir(parents=True, exist_ok=True)

        self.db_path = self.session_dir / "jobs.db"
        self._init_database()

        print(f"📦 Version: v{version_num}")
        print(f"📁 Session: {self.session_dir}")
        print(f"🗄️  Job database: {self.db_path}")

    def _init_database(self):
        """Initialize SQLite database."""
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        cursor = self.conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS catalog_pages (
                page_num INTEGER PRIMARY KEY,
                url TEXT,
                status TEXT DEFAULT 'pending',
                products_found INTEGER DEFAULT 0,
                scraped_at TEXT,
                error TEXT
            )
        ''')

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

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')

        self.conn.commit()

    def save_metadata(self, key, value):
        """Save metadata."""
        cursor = self.conn.cursor()
        cursor.execute(
            'INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)',
            (key, json.dumps(value))
        )
        self.conn.commit()

    def add_product_url(self, url):
        """Add product URL to queue."""
        cursor = self.conn.cursor()
        cursor.execute(
            'INSERT OR IGNORE INTO products (url, status) VALUES (?, ?)',
            (url, 'pending')
        )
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
        query = f"UPDATE products SET {', '.join(update_parts)} WHERE url = ?"
        cursor.execute(query, values)
        self.conn.commit()

    def discover_catalog_products(self, catalog_url, category_keywords):
        """
        Discover products from catalog (no search).
        Filter categories by keywords.
        """
        print(f"\n{'='*70}")
        print("PHASE 1: DISCOVERING PRODUCTS FROM CATALOG")
        print(f"{'='*70}\n")

        self.save_metadata('catalog_url', catalog_url)
        self.save_metadata('category_keywords', category_keywords)
        self.base_url = '/'.join(catalog_url.split('/')[:3])

        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.set_viewport_size({"width": 1280, "height": 720})
        page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })

        try:
            print(f"🌐 Navigating to catalog: {catalog_url}...")
            page.goto(catalog_url, wait_until="load", timeout=60000)
            time.sleep(3)

            # Switch to English
            print(f"🌍 Switching to English...")
            self._switch_to_english(page)

            print(f"📂 Finding product categories...")
            html_content = page.content()

            # Extract all category links
            categories = self._extract_categories(html_content, category_keywords)

            print(f"  → Found {len(categories)} relevant categories (filtered by keywords)")

            total_products = set()

            # Navigate each category
            for i, cat in enumerate(categories, 1):
                cat_url = cat['url']
                cat_name = cat['name']

                print(f"\n  [{i}/{len(categories)}] Category: {cat_name[:50]}...")
                print(f"    ↳ {cat_url}")

                products = self._drill_into_category(page, cat_url)
                total_products.update(products)

                print(f"    ✓ Found {len(products)} products")

                for url in products:
                    self.add_product_url(url)

            print(f"\n📊 Total Products Found: {len(total_products)}")

        finally:
            page.close()
            browser.close()
            playwright.stop()

    def _switch_to_english(self, page):
        """Switch to English language."""
        try:
            lang_selectors = [
                'a[href*="/en/"]',
                'a[href*="lang=en"]',
                'button[aria-label*="English" i]',
                'a:has-text("English")',
                'a:has-text("EN")',
            ]

            for selector in lang_selectors:
                try:
                    lang_button = page.wait_for_selector(selector, timeout=2000)
                    if lang_button:
                        lang_button.click()
                        time.sleep(3)
                        print("  ✓ Switched to English")
                        return True
                except:
                    continue

            print("  → Already in English")
            return False
        except:
            return False

    def _extract_categories(self, html, keywords):
        """Extract category links filtered by keywords."""
        soup = BeautifulSoup(html, 'html.parser')
        categories = []

        links = soup.find_all('a', href=True)
        for link in links:
            href = link['href']
            text = link.get_text(strip=True).lower()

            # Check if link matches keywords
            if any(kw.lower() in href.lower() or kw.lower() in text for kw in keywords):
                url = self._make_absolute_url(href)
                if url and url.startswith('http'):
                    categories.append({
                        'url': url,
                        'name': link.get_text(strip=True)
                    })

        # Remove duplicates
        seen = set()
        unique_cats = []
        for cat in categories:
            if cat['url'] not in seen:
                seen.add(cat['url'])
                unique_cats.append(cat)

        return unique_cats

    def _drill_into_category(self, page, category_url, visited_urls=None, depth=0, filter_keywords=None):
        """Navigate category and extract products with loop prevention and keyword filtering."""
        if visited_urls is None:
            visited_urls = set()

        # Prevent infinite loops
        if category_url in visited_urls:
            return []

        # Limit recursion depth
        if depth > 3:
            return []

        visited_urls.add(category_url)

        # Refrigeration/AC keywords for filtering
        if filter_keywords is None:
            filter_keywords = [
                'refrigeration', 'refrigerator', 'refrigerators',
                'air conditioning', 'air-conditioning', 'air conditioner', 'air-conditioner',
                'a/c', 'hvac', 'hvacr', 'refrigerant', 'cooling'
            ]

        # Case-sensitive keywords (AC should only match uppercase)
        case_sensitive_keywords = ['AC', 'A/C']

        try:
            page.goto(category_url, wait_until="load", timeout=30000)
            time.sleep(2)

            html_content = page.content()

            products = set()
            subcategories = set()

            # Extract all links
            soup = BeautifulSoup(html_content, 'html.parser')
            links = soup.find_all('a', href=True)

            for link in links:
                href = link['href']
                url = self._make_absolute_url(href)
                if not url or not url.startswith('http'):
                    continue

                # Get link text for keyword matching
                link_text = link.get_text(strip=True)
                link_text_lower = link_text.lower()
                href_lower = href.lower()

                # Check case-insensitive keywords
                matches_keywords = any(kw.lower() in href_lower or kw.lower() in link_text_lower for kw in filter_keywords)

                # Check case-sensitive keywords (AC, A/C as whole words)
                if not matches_keywords:
                    matches_keywords = any(kw in link_text or kw in href for kw in case_sensitive_keywords)

                # Product patterns
                product_patterns = ['/product/', '/p/', '/item/', '/products/', '-p-', '/pn/', '/sku/']
                if any(pattern in href.lower() for pattern in product_patterns):
                    # Only add if matches keywords
                    if matches_keywords:
                        products.add(url)
                        print(f"      ✓ Product match: {link_text[:40]}")
                    continue

                # Series/Category patterns - ADDED /series/
                category_patterns = ['/series/', '/category/', '/categories/', '/cat/', '/c/', '/family/']
                if any(pattern in href.lower() for pattern in category_patterns):
                    # Only keep /us/en/ locale to avoid language duplicates
                    # AND must match keywords
                    if '/us/en/' in url and url not in visited_urls and matches_keywords:
                        subcategories.add(url)
                        print(f"      → Series match: {link_text[:40]}")

            # Also check tables
            tables = soup.find_all('table')
            for table in tables:
                table_links = table.find_all('a', href=True)
                for link in table_links:
                    href = link['href']
                    url = self._make_absolute_url(href)
                    link_text = link.get_text(strip=True)
                    link_text_lower = link_text.lower()
                    href_lower = href.lower()

                    # Check case-insensitive keywords
                    matches_keywords = any(kw.lower() in href_lower or kw.lower() in link_text_lower for kw in filter_keywords)

                    # Check case-sensitive keywords
                    if not matches_keywords:
                        matches_keywords = any(kw in link_text or kw in href for kw in case_sensitive_keywords)

                    if url and any(pattern in href_lower for pattern in product_patterns):
                        if matches_keywords:
                            products.add(url)

            print(f"    → Depth {depth}: {len(products)} filtered products, {len(subcategories)} filtered subcategories")

            # If no products but found subcategories, drill into them
            if len(products) == 0 and len(subcategories) > 0:
                for i, subcat_url in enumerate(list(subcategories)[:10], 1):
                    print(f"      [{depth}.{i}] → {subcat_url.split('/')[-1][:50]}")
                    subcat_products = self._drill_into_category(page, subcat_url, visited_urls, depth + 1, filter_keywords)
                    products.update(subcat_products)

            return list(products)

        except Exception as e:
            print(f"      ✗ Error at depth {depth}: {str(e)[:50]}")
            return []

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
        """Download all products in parallel (same as orchestrator)."""
        print(f"\n{'='*70}")
        print("PHASE 2: DOWNLOADING ALL PRODUCTS")
        print(f"{'='*70}\n")

        cursor = self.conn.cursor()
        if self.max_products:
            cursor.execute("SELECT url FROM products WHERE status = 'pending' LIMIT ?", (self.max_products,))
        else:
            cursor.execute("SELECT url FROM products WHERE status = 'pending'")
        pending_urls = [row[0] for row in cursor.fetchall()]

        if not pending_urls:
            print("✓ No pending products")
            return

        print(f"📦 {len(pending_urls)} products to download")
        print(f"🔧 Using {self.max_workers} parallel workers\n")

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
                    print(f"[{completed}/{len(pending_urls)}] ✗ Error")

    def _download_product(self, url):
        """Download single product."""
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.set_viewport_size({"width": 1280, "height": 720})
        page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })

        try:
            self.update_product_status(url, 'in_progress')

            page.goto(url, wait_until="networkidle", timeout=60000)
            time.sleep(10)

            url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
            product_id = self._url_to_filename(url) + "_" + url_hash

            html_content = page.content()

            # Save HTML
            html_path = self.session_dir / "html" / f"{product_id}.html"
            html_path.write_text(html_content, encoding='utf-8')
            html_saved = True

            # Extract tables
            table_count = self._extract_product_tables(html_content, product_id)

            # Download PDFs
            pdf_count = self._download_pdfs(html_content, product_id)

            # Save JSON
            json_saved = self._save_json_data(html_content, product_id)

            # Screenshot
            screenshot_path = self.session_dir / "screenshots" / f"{product_id}.png"
            page.screenshot(path=str(screenshot_path))
            screenshot_saved = True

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

    def _extract_product_tables(self, html, product_id):
        """Extract product tables."""
        soup = BeautifulSoup(html, 'html.parser')
        tables = soup.find_all('table')

        if not tables:
            return 0

        tables_dir = self.session_dir / "tables"
        tables_dir.mkdir(exist_ok=True)

        count = 0
        all_tables_data = []

        for i, table in enumerate(tables, 1):
            try:
                table_data = {
                    'table_number': i,
                    'headers': [],
                    'rows': []
                }

                headers = table.find_all('th')
                if headers:
                    table_data['headers'] = [h.get_text(strip=True) for h in headers]

                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    if cells:
                        row_data = [cell.get_text(strip=True) for cell in cells]
                        table_data['rows'].append(row_data)

                if table_data['rows']:
                    all_tables_data.append(table_data)
                    count += 1

            except:
                continue

        if all_tables_data:
            tables_path = tables_dir / f"{product_id}_tables.json"
            tables_path.write_text(json.dumps(all_tables_data, indent=2), encoding='utf-8')

        return count

    def _download_pdfs(self, html, product_id):
        """Download PDFs."""
        import re
        soup = BeautifulSoup(html, 'html.parser')
        pdf_links = soup.find_all('a', href=re.compile(r'\.pdf', re.I))
        count = 0

        for i, link in enumerate(pdf_links[:5], 1):
            href = link.get('href')
            if href:
                pdf_url = self._make_absolute_url(href)
                if pdf_url:
                    try:
                        response = requests.get(pdf_url, timeout=30)
                        if response.status_code == 200:
                            pdf_path = self.session_dir / "pdf" / f"{product_id}_{i}.pdf"
                            pdf_path.write_bytes(response.content)
                            count += 1
                    except:
                        pass
        return count

    def _save_json_data(self, html, product_id):
        """Save embedded JSON."""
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

    def _url_to_filename(self, url):
        """Convert URL to filename."""
        parts = url.rstrip('/').split('/')
        name = parts[-1] if parts else 'page'
        import re
        name = re.sub(r'[^\w\-]', '_', name)
        return name[:50]

    def run_catalog_harvest(self, catalog_url, competitor_name, product_category, category_keywords):
        """Run complete catalog harvest."""
        try:
            self.create_session(competitor_name, product_category)
            self.discover_catalog_products(catalog_url, category_keywords)
            self.download_all_products()

            print(f"\n{'='*70}")
            print("✓ CATALOG HARVEST COMPLETE")
            print(f"{'='*70}")
            print(f"\n📁 Data saved to: {self.session_dir}")

            return self.session_dir

        finally:
            if self.conn:
                self.conn.close()
