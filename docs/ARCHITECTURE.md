# Competitor Scraping Platform - Architecture Documentation

## Overview

A production-grade web scraping platform for comprehensive competitor intelligence in the HVAC/Refrigeration industry. The system automatically discovers, downloads, and organizes product data from competitor websites at scale.

---

## System Architecture

### High-Level Design

```
┌─────────────────────────────────────────────────────────────────┐
│                      Scraping Orchestrator                       │
│                    (Main Control System)                         │
└─────────────────────────────────────────────────────────────────┘
                              │
                ┌─────────────┴──────────────┐
                │                            │
        ┌───────▼────────┐          ┌───────▼────────┐
        │  Phase 1:      │          │  Phase 2:      │
        │  Discovery     │          │  Download      │
        │                │          │                │
        │ • Navigate all │          │ • Parallel     │
        │   search pages │          │   workers      │
        │ • Extract URLs │          │ • Complete     │
        │ • Save to DB   │          │   data fetch   │
        └────────────────┘          └────────────────┘
                │                            │
                └─────────────┬──────────────┘
                              │
                    ┌─────────▼─────────┐
                    │  SQLite Database  │
                    │  (Job Tracking)   │
                    └───────────────────┘
                              │
                    ┌─────────▼─────────┐
                    │  File Storage     │
                    │  • HTML           │
                    │  • JSON           │
                    │  • PDF            │
                    │  • Screenshots    │
                    └───────────────────┘
```

---

## Core Components

### 1. Scraping Orchestrator (`scraping_orchestrator.py`)

**Purpose:** Master controller for complete scraping operations

**Key Features:**
- Two-phase scraping (Discovery → Download)
- SQLite-based job queue
- Parallel processing (configurable workers)
- Progress tracking and statistics
- Resume capability for interrupted sessions

**Workflow:**

```python
Phase 1: Discovery
  1. Navigate to competitor site
  2. Execute product search
  3. Iterate through ALL pagination pages
  4. Extract ALL product URLs
  5. Save URLs to jobs database

Phase 2: Download
  1. Fetch pending URLs from database
  2. Spawn N parallel workers
  3. Each worker downloads complete product data:
     - Raw HTML
     - Embedded JSON
     - PDF datasheets
     - Screenshots
  4. Update database on completion
  5. Continue until all products processed
```

**Database Schema:**

```sql
-- Track which search pages have been scraped
CREATE TABLE search_pages (
    page_num INTEGER PRIMARY KEY,
    status TEXT DEFAULT 'pending',
    products_found INTEGER,
    scraped_at TEXT,
    error TEXT
);

-- Track which products have been downloaded
CREATE TABLE products (
    url TEXT PRIMARY KEY,
    status TEXT DEFAULT 'pending',
    html_saved BOOLEAN,
    pdf_count INTEGER,
    json_saved BOOLEAN,
    screenshot_saved BOOLEAN,
    scraped_at TEXT,
    error TEXT
);

-- Store session metadata
CREATE TABLE metadata (
    key TEXT PRIMARY KEY,
    value TEXT
);
```

**Status Flow:**
```
Search Pages: pending → completed/failed
Products:     pending → in_progress → completed/failed
```

---

### 2. Data Harvester (`data_harvester.py`)

**Purpose:** Simplified single-threaded harvester for quick jobs

**Features:**
- Complete data collection from individual products
- Multi-format support (HTML, JSON, PDF)
- Pagination handling
- Screenshot capture

**Use Case:** Quick scraping jobs or testing

---

### 3. Smart Scraper (`smart_scraper.py`)

**Purpose:** Intelligent pattern-based scraper (no AI APIs)

**Features:**
- Heuristic-based navigation
- Multiple extraction strategies
- Works without API costs
- Specification extraction from tables, lists, text

**Extraction Strategies:**
1. Table-based specs (`<table>`)
2. Definition lists (`<dl>`, `<dt>`, `<dd>`)
3. Labeled elements (class patterns)
4. Text pattern matching (key: value)

---

### 4. AI Agent Scraper (`ai_agent_scraper.py`)

**Purpose:** Vision-based autonomous scraper (requires Claude API)

**Features:**
- Uses Claude's vision to understand pages
- Makes navigation decisions autonomously
- Adapts to any site structure
- Extracts data intelligently

**Status:** Built but optional (requires API key)

---

## Data Organization

### Session Directory Structure

```
harvested_data/
└── Parker_solenoid_valve_20251025_122056/
    ├── jobs.db                    # Job tracking database
    ├── summary.json               # Final statistics
    ├── manifest.json              # File inventory (legacy)
    ├── html/
    │   ├── search_page_1.html
    │   ├── search_page_2.html
    │   ├── product_ABC123.html
    │   └── ...
    ├── json/
    │   ├── product_ABC123_1.json  # Structured data
    │   └── ...
    ├── pdf/
    │   ├── product_ABC123_1.pdf   # Datasheets
    │   └── ...
    └── screenshots/
        ├── product_ABC123.png     # Visual reference
        └── ...
```

---

## Parallel Processing

### Worker Design

**Architecture:**
- ThreadPoolExecutor with N workers (default: 3)
- Each worker has independent browser instance
- SQLite handles concurrent database access
- No shared state between workers (thread-safe)

**Why 3 workers?**
- Balance between speed and politeness
- Avoids overwhelming target servers
- Reduces chance of getting blocked
- Can be adjusted via `--workers` flag

**Race Condition Prevention:**
- SQLite's built-in locking mechanism
- Each update uses atomic transactions
- Status transitions prevent duplicate work

```python
Worker 1: product_001 (in_progress) → completed
Worker 2: product_002 (in_progress) → completed
Worker 3: product_003 (in_progress) → completed
         ↓
All workers query for next pending products
         ↓
Worker 1: product_004 (in_progress)
Worker 2: product_005 (in_progress)
Worker 3: product_006 (in_progress)
```

---

## Resume Capability

### How It Works

**Crash Scenario:**
```
Scraping 1000 products:
  ✓ 0-500: completed
  ✗ 501: crash/interrupt
  ? 502-1000: pending
```

**Resume:**
```bash
python run_complete_scrape.py --resume harvested_data/Parker_solenoid_valve_20251025_122056
```

**What Happens:**
1. Loads existing jobs.db
2. Identifies pending products (502-1000)
3. Continues downloading from where it stopped
4. No duplicate work
5. Updates same database

---

## Data Extraction

### Multi-Format Support

**1. HTML Pages**
- Raw HTML saved for backup
- Specifications extracted using multiple strategies
- Full page content preserved

**2. Embedded JSON**
- Parker (and many sites) embed structured data in `<script type="application/json">`
- Contains complete product information
- Already structured - minimal parsing needed

**Example:**
```json
{
  "part-number": "20CC06TV7C7G",
  "name": "G7 SERIES Solenoid Valves",
  "technical-specifications": [
    {"Pressure": "110 psig"},
    {"Temperature": "32-131°F"},
    ...
  ]
}
```

**3. PDF Datasheets**
- Downloaded when available
- Contain detailed technical specs
- Can be parsed later with PyPDF2

**4. Screenshots**
- Visual reference for verification
- Useful for debugging extraction issues

---

## Competitors Configuration

### Current Targets

```json
{
  "competitors": [
    {
      "name": "parker",
      "display_name": "Parker",
      "url": "https://www.parker.com"
    },
    {
      "name": "sanhua",
      "display_name": "Sanhua Europe",
      "url": "https://www.sanhuaeurope.com/en"
    },
    {
      "name": "sporlan",
      "display_name": "Sporlan",
      "url": "https://www.parker.com/us/en/divisions/sporlan-division.html"
    },
    {
      "name": "copeland",
      "display_name": "Copeland Alco Controls",
      "url": "https://www.copeland.com/en-gb/brands/alco-controls"
    }
  ]
}
```

---

## Specifications Tracked

### Priority Specifications for Solenoid Valves

**Temperature:**
- Operating temperature range
- Ambient temperature
- Media temperature

**Pressure:**
- Maximum working pressure
- Minimum pressure differential
- Pressure rating

**Electrical:**
- Voltage (VAC/VDC)
- Frequency
- Power consumption
- Coil type

**Mechanical:**
- Port size / Orifice diameter
- Connection type (NPT, BSP, SAE)
- Body material
- Seal material
- Dimensions (L×W×H)
- Weight

**Performance:**
- Flow coefficient (Cv/Kv)
- Response time
- Cycle life
- Leak rate

**Standards:**
- Certifications (CE, UL, ATEX)
- IP rating
- Compliance standards

---

## Performance Metrics

### Expected Performance

**Discovery Phase:**
- ~2-5 seconds per search page
- 50-200 products found per page
- Total discovery: 5-15 minutes for 1000 products

**Download Phase (3 workers):**
- ~3-5 seconds per product
- Parallel: 3 products every 5 seconds = ~36 products/minute
- 1000 products: ~30-45 minutes

**Total Time (1000 products):**
- Discovery: 10 minutes
- Download: 35 minutes
- **Total: ~45 minutes**

### Resource Usage

**Network:**
- Bandwidth: ~5-10 MB per product (with PDFs)
- Requests: ~5-10 per product

**Storage:**
- HTML: ~50-200 KB per product
- JSON: ~10-50 KB per product
- PDF: ~500 KB - 2 MB per product
- Screenshots: ~200-500 KB per product
- **Total: ~1-3 MB per product**
- **1000 products: ~1-3 GB**

---

## Error Handling

### Failure Scenarios

**1. Network Errors**
- Timeout: Retry with exponential backoff
- Connection failed: Mark as failed, continue
- 403/429: Slow down, add delays

**2. Parsing Errors**
- JSON parse failed: Log error, save raw data
- HTML extraction failed: Save HTML for manual review

**3. Worker Crashes**
- Product marked in_progress but worker died
- Resume will detect and retry
- Database prevents data loss

**4. Site Structure Changes**
- Scraper may fail to find elements
- Error logged to database
- Manual intervention required

---

## Future Enhancements

### Planned Features

**1. Data Parser**
- Extract specs from harvested HTML/JSON
- Normalize data formats
- Handle multi-language content
- Store in structured database

**2. CLI Interface**
- User-friendly command-line tool
- Interactive mode for configuration
- Real-time progress visualization

**3. Product Matching**
- Compare competitor products
- Find equivalent products
- Price comparison
- Specification matching

**4. API Layer**
- REST API for querying scraped data
- Integration with main application
- Real-time scraping triggers

**5. Scheduled Updates**
- Cron-based periodic scraping
- Track price changes over time
- Detect new products
- Alert on changes

---

## Technology Stack

| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| Language | Python | 3.13+ | Core implementation |
| Browser Automation | Playwright | 1.55+ | Web scraping |
| HTML Parsing | BeautifulSoup4 | 4.12+ | Data extraction |
| Database | SQLite | 3.x | Job tracking |
| Concurrency | ThreadPoolExecutor | Built-in | Parallel processing |
| HTTP Client | Requests | 2.31+ | File downloads |
| AI (Optional) | Anthropic Claude | - | Autonomous scraping |

---

## Best Practices

### Ethical Scraping

1. **Respect robots.txt** - Check before scraping
2. **Rate limiting** - 2-3 second delays between requests
3. **Proper User-Agent** - Identify as legitimate bot
4. **Terms of Service** - Comply with site policies
5. **Minimal load** - Don't overwhelm servers

### Data Quality

1. **Verification** - Screenshot for visual verification
2. **Redundancy** - Save raw data (HTML) + parsed data
3. **Deduplication** - URL-based uniqueness
4. **Error tracking** - Log all failures

### Maintainability

1. **Modular design** - Separate concerns
2. **Configuration-driven** - Easy to add competitors
3. **Logging** - Comprehensive error logs
4. **Documentation** - Code comments and docs

---

## Troubleshooting

### Common Issues

**Problem:** No products found
- Check if search executed correctly
- Verify search box selectors
- Inspect search results page HTML

**Problem:** Scraping very slow
- Increase `--workers` (but be polite!)
- Check network speed
- Verify not being rate-limited

**Problem:** Many failures
- Check error messages in jobs.db
- Site structure may have changed
- May need to update selectors

**Problem:** Out of disk space
- Large PDF downloads can fill disk
- Limit PDF downloads or skip screenshots
- Clean old sessions

---

## Maintenance

### Regular Tasks

**Weekly:**
- Review failed products
- Check for site structure changes
- Update selectors if needed

**Monthly:**
- Clean old sessions (archive or delete)
- Verify scraper still works
- Update dependencies

**As Needed:**
- Add new competitors
- Update specifications list
- Adjust worker count based on performance

---

**Last Updated:** 2025-10-25
**Version:** 1.0
**Status:** Production-Ready
