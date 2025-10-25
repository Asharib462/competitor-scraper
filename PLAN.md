# Competitor Scraping Platform - Master Plan

## Project Overview

**Goal:** Build a flexible platform that scrapes competitor product data and enables intelligent product matching.

**Target Industry:** Industrial HVAC/Refrigeration Components
**Initial Focus:** Solenoid valves and coils

---

## Competitors

1. **Parker** - https://www.parker.com/dk/da/home.html
2. **Sporlan** (Parker Division) - https://www.parker.com/us/en/divisions/sporlan-division.html
3. **Sanhua Europe** - https://www.sanhuaeurope.com/en
4. **Copeland Alco Controls** - https://www.copeland.com/en-gb/brands/alco-controls

---

## System Architecture

### User Workflow
```
1. User Input:
   - Competitor name
   - Product search term
   - Specifications to extract (voltage, pressure, dimensions, etc.)

2. System Processing:
   - Loads appropriate scraper
   - Searches competitor site
   - Extracts all available data
   - Filters requested specifications
   - Saves to database

3. Output:
   - Product list with specifications
   - Export options (CSV, JSON)
   - Saved in database for future queries
```

### Components

#### 1. CLI Interface (Phase 1)
```bash
python scraper.py --competitor parker --product "solenoid valve" --specs voltage,pressure,dimensions
```

#### 2. Core Scraping Engine
- Base `CompetitorScraper` class
- Individual scrapers for each competitor (inherit base)
- Two-tier approach: Try API first, fallback to HTML scraping

#### 3. Database (SQLite)
- `competitors` - Competitor information
- `products` - All scraped products with flexible JSON specs
- `scrape_jobs` - Track user requests and history

#### 4. Configuration System
- `config/specs_config.json` - Define all possible specifications
- `config/competitors_config.json` - Competitor URLs and settings

---

## Technology Stack

| Component | Technology | Rationale |
|-----------|------------|-----------|
| Language | Python 3.x | Best ecosystem for web scraping |
| Database | SQLite | Simple, file-based, no setup |
| HTML Parsing | BeautifulSoup4 + Requests | Fast for static sites |
| Browser Automation | Playwright | For JavaScript-heavy sites |
| CLI Framework | argparse / click | Built-in / user-friendly |
| Version Control | Git | Track changes |

---

## Implementation Phases

### Phase 1: Foundation (Week 1)
- [x] Project structure
- [ ] Database schema
- [ ] Configuration system
- [ ] Base scraper class
- [ ] CLI interface
- [ ] Test with 1 competitor (proof of concept)

### Phase 2: Scraper Library (Week 2)
- [ ] Parker scraper
- [ ] Sporlan scraper
- [ ] Sanhua scraper
- [ ] Copeland Alco Controls scraper
- [ ] Error handling and logging

### Phase 3: Enhancement (Week 3)
- [ ] Product matching algorithm
- [ ] Search/filter saved products
- [ ] Export functionality
- [ ] Scheduled updates (cron)

### Phase 4: Scale (Future)
- [ ] Web interface (Flask/FastAPI)
- [ ] API for integration with main app
- [ ] Advanced matching (embeddings/ML)
- [ ] Price tracking over time

---

## Database Schema

```sql
-- Competitors
CREATE TABLE competitors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    website_url TEXT NOT NULL,
    scraper_class TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Products
CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    competitor_id INTEGER NOT NULL,
    product_name TEXT NOT NULL,
    model_number TEXT,
    category TEXT,
    description TEXT,
    specifications JSON,  -- Flexible JSON field for all specs
    images JSON,          -- Array of image URLs
    datasheet_url TEXT,
    source_url TEXT NOT NULL,
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (competitor_id) REFERENCES competitors(id)
);

-- Scrape Jobs (track requests)
CREATE TABLE scrape_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    competitor_name TEXT NOT NULL,
    product_search TEXT NOT NULL,
    requested_specs JSON,
    status TEXT,  -- pending, completed, failed
    products_found INTEGER DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);
```

---

## Key Specifications for Solenoid Valves

### Priority Specs to Extract:
- **Electrical:**
  - Voltage (V, VAC, VDC)
  - Frequency (Hz)
  - Power consumption (W)
  - Coil type

- **Mechanical:**
  - Connection type (NPT, BSP, SAE, etc.)
  - Port size / Orifice diameter
  - Body material (brass, stainless steel, etc.)
  - Seal material

- **Performance:**
  - Pressure rating (bar, psi, MPa)
  - Temperature range (°C, °F)
  - Flow coefficient (Cv, Kv)
  - Response time

- **Dimensions:**
  - Length, width, height
  - Weight
  - Mounting type

- **Standards & Certifications:**
  - CE, UL, ATEX, etc.

---

## Scraping Strategy

### Efficiency Hierarchy:
1. **Check for APIs** (fastest, most reliable)
   - Inspect network traffic in DevTools
   - Look for JSON endpoints

2. **Structured HTML Scraping** (good efficiency)
   - CSS selectors / XPath
   - Works for static sites

3. **Browser Automation** (slower, use as fallback)
   - Playwright for JavaScript-heavy sites
   - Handle dynamic content

4. **AI Agent** (last resort, expensive)
   - For completely unknown sites
   - Adaptive to layout changes

### Rate Limiting & Ethics:
- Respect robots.txt
- Add delays between requests (1-2 seconds)
- Use proper User-Agent headers
- Comply with terms of service
- Cache results to minimize requests

---

## File Structure

```
competitor-scraper/
├── PLAN.md                 # This file
├── README.md               # Project setup and usage
├── requirements.txt        # Python dependencies
├── .gitignore             # Git ignore rules
│
├── config/
│   ├── competitors.json   # Competitor configurations
│   └── specs.json         # Specification definitions
│
├── database/
│   ├── schema.sql         # Database schema
│   ├── db.py              # Database connection & operations
│   └── competitor_data.db # SQLite database (created on first run)
│
├── scrapers/
│   ├── __init__.py
│   ├── base_scraper.py    # Base scraper class
│   ├── parker_scraper.py
│   ├── sanhua_scraper.py
│   ├── sporlan_scraper.py
│   └── copeland_scraper.py
│
├── utils/
│   ├── __init__.py
│   ├── api_detector.py    # Auto-detect hidden APIs
│   ├── data_parser.py     # Parse specs from text
│   └── logger.py          # Logging configuration
│
├── scraper.py             # Main CLI entry point
└── tests/
    └── test_scrapers.py   # Unit tests
```

---

## Next Steps

1. Initialize Git repository
2. Create project structure and files
3. Set up Python environment
4. Build database schema
5. Create configuration system
6. Implement base scraper class
7. Build CLI interface
8. Test with one competitor (Parker or Sanhua)

---

## Notes

- Start simple: CLI tool with one competitor
- Iterate quickly: Get one full workflow working
- Then scale: Add more competitors and features
- Focus on data quality over quantity
- Build for flexibility: Easy to add new competitors/specs

---

**Created:** 2025-10-25
**Last Updated:** 2025-10-25
