# Product Matching Platform

**Find Danfoss equivalents to competitor HVAC/Refrigeration products instantly.**

A complete MVP solution for industrial product matching, featuring:
- 🔍 Advanced multi-field specification search
- 📷 Image-based product identification (Gemini Vision AI)
- 📊 Pre-computed similarity scores (0-100%)
- ⚡ Fast API (<100ms response time)
- 🎨 Professional web interface with tabbed navigation
- 💾 855 products indexed (566 Danfoss, 289 competitors)

---

## 🚀 Quick Start

### Option A: Docker (Recommended - One Command)

The easiest way to run everything:

**With Gemini API key (enables image recognition):**
```bash
GEMINI_API_KEY=your-api-key-here docker-compose up --build
```

**Without Gemini API key:**
```bash
docker-compose up --build
```

**Using .env file:**
```bash
echo "GEMINI_API_KEY=your-api-key-here" > .env
docker-compose up --build
```

**What happens:**
1. First run: Database auto-created (~2 minutes)
2. Backend API starts on `http://localhost:8001`
3. Frontend starts on `http://localhost:8000`
4. Database persists in `./database/` (survives container restarts)

**Access the app:**
- **Frontend:** http://localhost:8000/spec-search.html
- **API:** http://localhost:8001
- **API Docs:** http://localhost:8001/docs

---

### Option B: Use Pre-built Database (30 seconds)

If the repository includes the database file:

**1. Start the API**
```bash
python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload
```
API available at: `http://localhost:8001`

**2. Start the Frontend (in new terminal)**
```bash
cd frontend && python3 -m http.server 8000
```
Frontend available at: `http://localhost:8000`

**3. Open in browser:** `http://localhost:8000/spec-search.html`

---

### Option C: Build Database from Source Data (2 minutes)

If you need to build the database from Excel files:

**1. Install dependencies**
```bash
pip3 install -r requirements.txt
```

**2. Build the database**
```bash
python3 setup_database.py
```
This will:
- Initialize database schema
- Import Danfoss products (566 products)
- Import Sporlan products (673 products)
- Import Parker products (if available)
- Compute 538+ product matches

**3. Start the API**
```bash
python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload
```

**4. Start the Frontend (in new terminal)**
```bash
cd frontend && python3 -m http.server 8000
```

**5. Open:** `http://localhost:8000/spec-search.html`

---

## 📊 Current Status

### ✅ What's Working (Production-Ready MVP)

**Database**
- ✅ 855 products imported (Danfoss, Sporlan, Parker)
- ✅ 538 pre-computed matches ready
- ✅ Smart matching algorithm (weighted scoring)
- ✅ 95 refrigerant types tracked

**API Backend**
- ✅ 3 REST endpoints (search, autocomplete, details)
- ✅ FastAPI with auto-generated docs
- ✅ <100ms response time
- ✅ Pydantic validation
- ✅ CORS enabled

**Web Frontend**
- ✅ Advanced search with 15+ specification fields
- ✅ Image upload for product identification (Gemini Vision)
- ✅ Tabbed navigation (Advanced Search / Image Upload)
- ✅ Match scoring (exact, equivalent, similar, alternative)
- ✅ Key specs comparison with visual indicators
- ✅ Notable differences highlighted
- ✅ Product detail modal
- ✅ Responsive design (desktop/tablet/mobile)
- ✅ Error/loading/empty states

**Documentation**
- ✅ API documentation (README_API.md)
- ✅ Database guide (README_DATABASE.md)
- ✅ UI/UX design doc (docs/UI_UX_DESIGN.md)
- ✅ Frontend guide (frontend/README.md)

---

## 📁 Project Structure

```
competitor-scraper/
├── Dockerfile                    # Docker image configuration
├── docker-compose.yml            # Container orchestration
├── docker-entrypoint.sh          # Auto DB setup + service start
├── .dockerignore                 # Docker build exclusions
│
├── api/                          # FastAPI backend
│   ├── main.py                   # API endpoints (520 lines)
│   └── models.py                 # Pydantic models (90 lines)
│
├── database/                     # SQLite database & scripts
│   ├── products.db               # Main database (855 products) - Generated
│   ├── init_db.py                # Database initialization
│   ├── import_danfoss.py         # Danfoss product importer
│   ├── import_competitor.py      # Competitor product importer
│   ├── compute_matches.py        # Matching algorithm
│   ├── db_status.py              # Database statistics
│   └── field_mappings.py         # Column name mappings
│
├── frontend/                     # Web interface (pure HTML/CSS/JS)
│   ├── spec-search.html          # Main page (Advanced Search + Image Upload)
│   ├── index.html                # Simple search page
│   ├── test-upload.html          # Test page for image upload
│   ├── styles.css                # Professional styling
│   ├── spec-search.css           # Advanced search styles
│   └── app.js                    # JavaScript logic
│
├── danfoss_data/                 # Source data files (committed to repo)
│   ├── Solenoid_Valves extract_06102025.xlsx
│   └── Updated_Solenoid_coils extract_06102025.xlsx
│
├── processed_data/               # Extracted competitor data (committed to repo)
│   ├── sporlan_extraction_gemini_pro_vision_ocr_context.xlsx
│   └── parker_products_extraction.xlsx
│
├── demo/                         # Demo outputs (NOT committed)
│   ├── parker_products.json
│   ├── sporlan_products.json
│   └── *.xlsx files
│
├── scrapers/                     # Web scrapers
│   ├── scraping_orchestrator.py  # Main scraping engine
│   └── parker_scraper.py         # Parker scraper
│
├── setup_database.py             # 🆕 One-command database setup
├── run_demo.py                   # Demo: scraping + extraction
├── demo_extraction_pipeline.py   # PDF extraction with Gemini
├── README.md                     # This file
└── requirements.txt              # Python dependencies
```

**Key Files to Run:**
- `setup_database.py` - Build database from Excel files
- `run_demo.py` - Run complete demo (requires Gemini API key)
- `demo_extraction_pipeline.py` - Extract data from PDFs (requires Gemini API key)

---

## 🎯 Example Usage

### Search for Danfoss Equivalent

**Via Web Interface:**
1. Open `http://localhost:8000/spec-search.html`
2. **Option A - Advanced Search:**
   - Enter model number: "B6F1"
   - Fill in specifications (voltage, pressure, flow, etc.)
   - Click "Find Alternatives"
3. **Option B - Image Upload:**
   - Switch to "Image Upload" tab
   - Upload product label/nameplate photo
   - Click "Identify Product"
4. See results with match scores and specifications

**Via API:**
```bash
curl "http://localhost:8000/api/v1/products/search?model_number=B6F1&manufacturer=sporlan&limit=5"
```

**Results:**
```json
{
  "total_results": 5,
  "danfoss_equivalents": [
    {
      "match_score": 75.0,
      "match_type": "similar",
      "product": {
        "model_number": "EVO 201",
        "inlet_connection_type": "ODF",
        "inlet_size_in": 0.375,
        "max_working_pressure_psi": 507.633,
        ...
      },
      "key_specs": [...],
      "differences": [
        "Port/Orifice size: 0.188\" vs 3.3mm",
        "Temperature range differs"
      ]
    }
  ]
}
```

---

## 🔧 Installation & Setup

### Prerequisites
- Python 3.8+
- pip

### 1. Install Dependencies

```bash
pip3 install -r requirements.txt
```

### 2. Database Setup

**Recommended: Use automated setup script**
```bash
python3 setup_database.py
```

This single command will:
1. Initialize database schema
2. Import Danfoss products from `danfoss_data/`
3. Import Sporlan products from `processed_data/sporlan_extraction_gemini_pro_vision_ocr_context.xlsx`
4. Import Parker products from `processed_data/parker_products_extraction.xlsx`
5. Compute all product matches

**Manual setup (advanced):**
```bash
# Step 1: Initialize database
python3 database/init_db.py

# Step 2: Import Danfoss products
python3 database/import_danfoss.py "danfoss_data/Solenoid_Valves extract_06102025.xlsx"

# Step 3: Import competitor products
python3 database/import_competitor.py sporlan "processed_data/sporlan_extraction_gemini_pro_vision_ocr_context.xlsx"
python3 database/import_competitor.py parker "processed_data/parker_products_extraction.xlsx"

# Step 4: Compute matches
python3 database/compute_matches.py
```

### 3. Start the API

```bash
python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload
```

API available at: `http://localhost:8001`
Interactive docs: `http://localhost:8001/docs`

### 4. Start Frontend (in new terminal)

```bash
cd frontend && python3 -m http.server 8000
```

Frontend available at: `http://localhost:8000`

### 5. Open in Browser

Navigate to: `http://localhost:8000/spec-search.html`

---

## 📚 Documentation

| Document | Description |
|----------|-------------|
| [README_API.md](README_API.md) | Complete API documentation with examples |
| [README_DATABASE.md](README_DATABASE.md) | Database guide and matching algorithm |
| [frontend/README.md](frontend/README.md) | Frontend usage and customization |
| [docs/UI_UX_DESIGN.md](docs/UI_UX_DESIGN.md) | UI/UX specifications |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Database schema design |

---

## 🎨 Features in Detail

### Smart Product Matching

Products are scored using weighted criteria (0-100 points):

**For Valves:**
- Inlet connection type: 15 pts
- Inlet size (±5% tolerance): 15 pts
- Outlet connection type: 15 pts
- Outlet size (±5% tolerance): 15 pts
- Max pressure (±10% tolerance): 15 pts
- Temperature range: 10 pts
- Flow coefficient (Cv/Kv): 10 pts
- Refrigerant compatibility: 5 pts

**Match Types:**
- **Exact** (95-100%): Nearly identical specifications
- **Equivalent** (85-94%): Highly compatible, minor differences
- **Similar** (70-84%): Compatible with some trade-offs
- **Alternative** (50-69%): Possible replacement, significant differences

### Real-time Autocomplete

Type any model number and get instant suggestions:
- Searches across all competitor products
- Filters by manufacturer (optional)
- Shows product type (valve/coil)
- 300ms debounce for smooth UX

### Detailed Comparisons

For each match, see:
- Visual spec comparison (✅ match, ⚠️ different)
- Notable differences highlighted
- Compatible coils (when available)
- Full specifications on click

---

## 🚢 Deployment

### Docker (Recommended)

The project includes production-ready Docker configuration:

```bash
# Build and run with docker-compose
GEMINI_API_KEY=your-key docker-compose up --build

# Or run in detached mode
GEMINI_API_KEY=your-key docker-compose up -d --build

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

**Docker files included:**
- `Dockerfile` - Multi-stage build with all dependencies
- `docker-compose.yml` - Orchestration with volumes and env vars
- `docker-entrypoint.sh` - Auto DB setup + service startup
- `.dockerignore` - Optimized build context

### Frontend (Static Hosting)

Deploy to **Netlify**, **Vercel**, or **GitHub Pages**:

1. Update `API_BASE_URL` in `frontend/app.js` to your production API
2. Upload `frontend/` folder
3. Done!

### Backend (API) - Manual Deployment

**Gunicorn:**
```bash
gunicorn api.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000
```

**Nginx Reverse Proxy:**
```nginx
location /api/ {
    proxy_pass http://localhost:8000/api/;
    proxy_set_header Host $host;
}
```

---

## 📊 Performance Benchmarks

| Metric | Value |
|--------|-------|
| Database size | ~5MB (855 products) |
| API response time | <100ms (pre-computed) |
| Autocomplete delay | <10ms |
| Product details | <20ms |
| Frontend page load | <1s |
| Total frontend size | 25KB (no framework!) |

---

## 🔄 Adding More Data

### Option 1: Import Existing Excel Data

If you have pre-processed Excel files:

```bash
python3 database/import_competitor.py <manufacturer> <excel_file>

# Example
python3 database/import_competitor.py sanhua "new_data/sanhua_products.xlsx"

# Re-compute matches after import
python3 database/compute_matches.py
```

### Option 2: Extract Data from PDFs (Gemini Vision)

For extracting data from PDF catalogs using AI:

**Requirements:**
- Gemini API Key (get from: https://makersuite.google.com/app/apikey)
- PDF catalog file

**Run extraction pipeline:**
```bash
export GEMINI_API_KEY='your-api-key-here'
python3 demo_extraction_pipeline.py
```

This will:
1. Convert PDF pages to images (200 DPI)
2. Extract product data using Gemini Vision AI
3. Generate structured JSON and Excel files in `processed_data/`
4. You can then import using Option 1 above

**Demo: Scrape + Extract Competitor Data**

To run the complete demo (Parker web scraping + Sporlan PDF extraction):

```bash
export GEMINI_API_KEY='your-api-key-here'
python3 run_demo.py
```

Output files in `demo/`:
- `parker_products.json` - Raw scraped data
- `parker_products_processed.json` - LLM-processed structured data
- `sporlan_products.json` - PDF extracted data
- Excel versions of all above

### Check Database Status

```bash
python3 database/db_status.py
```

---

## 🐛 Troubleshooting

### "Failed to search for products"
- **Fix:** Start the API: `python3 -m uvicorn api.main:app --reload`

### No autocomplete suggestions
- **Fix:** Select manufacturer first, or type more characters

### "No matches found"
- **Fix:** Verify product exists: `curl "http://localhost:8000/api/v1/products/autocomplete?q=YourModel"`
- If missing, check if matches are computed: `python3 database/compute_matches.py`

### CORS errors
- **Fix:** Already configured in `api/main.py`. Restart API if needed.

---

## 🛠️ Development

### Run Tests
```bash
# API tests
curl "http://localhost:8000/api/v1/products/search?model_number=B6F1&manufacturer=sporlan"

# Database query
sqlite3 database/products.db "SELECT COUNT(*) FROM product_matches"
```

### Add New Manufacturer

1. Add to `database/field_mappings.py`
2. Import data: `python3 database/import_competitor.py <name> <file>`
3. Compute matches: `python3 database/compute_matches.py`
4. Add to frontend dropdown in `frontend/index.html`

### Customize Frontend

Edit colors in `frontend/styles.css`:
```css
:root {
    --primary-color: #0066CC;  /* Change to your brand color */
}
```

---

## 📈 Roadmap

### MVP (Current) ✅
- [x] Database with 855 products
- [x] Pre-computed matching (538 matches)
- [x] FastAPI backend (3 endpoints)
- [x] Web frontend with autocomplete
- [x] Complete documentation

### Next Steps
- [ ] Populate valve-coil compatibility table
- [ ] Add more competitor products (Sanhua, Alco)
- [ ] Implement caching layer (Redis) for high-traffic
- [ ] Add product images
- [ ] Export results to PDF/CSV
- [ ] Admin interface for data management

---

## 🎉 Success Metrics

**What We Built:**
- ✅ **855 products** indexed across 3 manufacturers
- ✅ **538 matches** pre-computed for instant results
- ✅ **3 API endpoints** with <100ms response time
- ✅ **Web interface** with no build process (pure HTML/CSS/JS)
- ✅ **Complete documentation** (4 README files + design docs)
- ✅ **Production-ready** MVP in record time

**Example Search Results:**
- Sporlan B6F1 → 5 Danfoss matches (75% similar)
- Response time: 45ms
- Data completeness: 70%+ for critical fields

---

## 📄 License

MIT

---

## 🤝 Contributing

See individual documentation files for specific areas:
- API changes: See `README_API.md`
- Database changes: See `README_DATABASE.md`
- Frontend changes: See `frontend/README.md`

---

## 📞 Support

### Quick Links
- **API Docs:** http://localhost:8000/docs (when running)
- **Database Status:** `python3 database/db_status.py`
- **GitHub Issues:** [Report bugs/features]

### Common Commands
```bash
# Start API
./start_api.sh

# Check database
python3 database/db_status.py

# Import data
python3 database/import_competitor.py <mfr> <file>

# Compute matches
python3 database/compute_matches.py
```

---

**Built for MVP speed. Ready for production scale. 🚀**
