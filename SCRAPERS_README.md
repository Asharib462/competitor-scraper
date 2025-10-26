# Competitor Scraper Project - Organization

## Active Scrapers

### 1. Catalog Scraper (PDF Downloader)
**File:** `scrapers/google_catalog_downloader.py`

**Purpose:** Search DuckDuckGo for competitor catalog PDFs and download them

**Usage:**
```bash
python -m scrapers.google_catalog_downloader --company "Parker" --category "Refrigeration Solenoid Valves"
```

**Output:** `catalogs/{company}/`

**Dependencies:** None (standalone module)

**Status:** ✓ Verified Working (Downloaded 8 Parker catalogs, 44MB total)

---

### 2. Website Scraper (Product Page Scraper)
**Files:**
- `run_complete_scrape.py` (entry point)
- `scrapers/scraping_orchestrator.py` (main logic)
- `scrapers/__init__.py` (package init)

**Purpose:** Scrape Parker website for product data and PDFs
- Go to homepage
- Search for products
- Extract product URLs from tables
- Download product pages and PDFs from "Related Documents" sections

**Usage:**
```bash
python run_complete_scrape.py --max-products 100 --workers 3
```

**Output:** `harvested_data/v{N}/{session}/`

**Dependencies:** `scrapers/scraping_orchestrator.py`

**Status:** ✓ Verified Working (Discovered 1,751 products)

---

## Alternative Scraper Variants

Located in `scraper_variants/`:

1. **scaled_scraper.py** - Direct G7 category scraper (goes to G7 page, extracts from table)
2. **simple_scraper.py** - Simple homepage search variant

These are committed but not the main scrapers. Use for reference or testing.

---

## Archived Files

### Test Files (`archived_scrapers/test_files/`)
- test_document_download.py
- test_smart_scraper.py
- test_ai_agent.py
- test_parker.py
- test_harvester.py
- test_pagination_simple.py
- test_table_extraction.py
- test_table_pagination.py

**Total:** 8 files

### Old Scrapers (`archived_scrapers/old_scrapers/`)
- download_catalogs.py (replaced by google_catalog_downloader.py)
- catalog_scraper.py
- ai_agent_scraper.py
- base_scraper.py
- parker_scraper.py (replaced by scraping_orchestrator.py)
- smart_scraper.py
- data_harvester.py

**Total:** 7 files

---

## Project Structure

```
competitor-scraper/
├── run_complete_scrape.py           ⭐ Website Scraper (Entry)
├── scrapers/
│   ├── __init__.py
│   ├── google_catalog_downloader.py ⭐ Catalog Scraper
│   └── scraping_orchestrator.py     ⭐ Website Scraper (Logic)
├── scraper_variants/
│   ├── scaled_scraper.py
│   └── simple_scraper.py
├── archived_scrapers/
│   ├── test_files/       (8 files)
│   └── old_scrapers/     (7 files)
├── catalogs/             (Downloaded PDF catalogs)
└── harvested_data/       (Scraped product data)
```

---

## Quick Start

### Download Catalogs:
```bash
python -m scrapers.google_catalog_downloader --company "Parker" --category "Refrigeration Solenoid Valves"
```

### Scrape Website Products:
```bash
python run_complete_scrape.py --max-products 10 --workers 2
```

---

## Notes

- Both scrapers use **non-headless mode** (`headless=False`) to bypass CDN blocking
- Website scraper uses `https://ph.parker.com` (not `www.parker.com`)
- Catalog scraper searches DuckDuckGo and downloads all found PDFs
- Website scraper supports resume functionality if interrupted
