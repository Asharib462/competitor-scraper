# Product Matching API Documentation

FastAPI backend for finding Danfoss equivalents to competitor HVAC products.

## 🚀 Quick Start

### Installation

```bash
# Install dependencies
pip3 install fastapi uvicorn pydantic pandas openpyxl

# Or install from requirements.txt
pip3 install -r requirements.txt
```

### Run the API

```bash
# From project root
python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8000

# With auto-reload for development
python3 -m uvicorn api.main:app --reload
```

The API will be available at: `http://localhost:8000`

**Interactive API docs:** `http://localhost:8000/docs`

---

## 📡 API Endpoints

### 1. Health Check

**GET** `/`

Check API status.

**Response:**
```json
{
  "status": "ok",
  "service": "Product Matching API",
  "version": "1.0.0"
}
```

---

### 2. Product Search

**GET** `/api/v1/products/search`

Find Danfoss equivalents for a competitor product.

**Parameters:**
- `model_number` (required): Competitor product model number (e.g., "B6F1")
- `manufacturer` (required): Competitor manufacturer name (e.g., "sporlan", "parker")
- `limit` (optional): Maximum results to return (default: 10, max: 50)

**Example Request:**
```bash
curl "http://localhost:8000/api/v1/products/search?model_number=B6F1&manufacturer=sporlan&limit=5"
```

**Example Response:**
```json
{
  "query": {
    "model_number": "B6F1",
    "manufacturer": "sporlan"
  },
  "total_results": 5,
  "danfoss_equivalents": [
    {
      "match_score": 75.0,
      "match_type": "similar",
      "product": {
        "id": 6229,
        "model_number": "EVO 201",
        "product_name": "Solenoid valve",
        "series": "Air Conditioning and Commercial Refrigeration",
        "manufacturer": "Danfoss A/S",
        "inlet_connection_type": "ODF",
        "inlet_size_in": 0.375,
        "outlet_connection_type": "ODF",
        "outlet_size_in": 0.375,
        "max_working_pressure_psi": 507.633,
        "medium_temp_min_c": -40.0,
        "medium_temp_max_c": 95.0,
        "voltage_ac": 230.0,
        "frequency_hz": 50.0,
        "kv_value": 0.27,
        "orifice_size_mm": 3.3,
        "refrigerants": ["R134a;R22/R407C;R23;R404A/R507A;R407A;R410A"]
      },
      "key_specs": [
        {
          "name": "Connection",
          "value": "0.375\" ODF inlet/outlet",
          "status": "match",
          "icon": "✅"
        },
        {
          "name": "Max Pressure",
          "value": "508 PSI",
          "status": "match",
          "icon": "✅"
        },
        {
          "name": "Temperature",
          "value": "-40.0°C to 95.0°C",
          "status": "neutral",
          "icon": "🌡️"
        },
        {
          "name": "Voltage",
          "value": "230V AC",
          "status": "neutral",
          "icon": "⚡"
        },
        {
          "name": "Flow (Kv)",
          "value": "0.27",
          "status": "neutral",
          "icon": "💧"
        }
      ],
      "compatible_coils": [],
      "differences": [
        "Port/Orifice size: 0.188\" vs 3.3mm",
        "Temperature range differs",
        "Flow coefficient differs",
        "Limited refrigerant overlap"
      ]
    }
  ]
}
```

**Match Types:**
- `exact` (95-100%): Nearly identical specifications
- `equivalent` (85-94%): Highly compatible, minor differences
- `similar` (70-84%): Compatible with some trade-offs
- `alternative` (50-69%): Possible replacement, significant differences

**Error Responses:**

404 - Manufacturer not found:
```json
{
  "detail": "Manufacturer 'unknown' not found"
}
```

404 - Product not found:
```json
{
  "detail": "Product 'XYZ123' not found for manufacturer 'sporlan'"
}
```

---

### 3. Autocomplete

**GET** `/api/v1/products/autocomplete`

Get model number suggestions as user types.

**Parameters:**
- `q` (required): Search query (min 1 character)
- `manufacturer` (optional): Filter by manufacturer (e.g., "sporlan")
- `limit` (optional): Maximum suggestions (default: 10, max: 50)

**Example Request:**
```bash
# Search across all competitor manufacturers
curl "http://localhost:8000/api/v1/products/autocomplete?q=B6"

# Search within specific manufacturer
curl "http://localhost:8000/api/v1/products/autocomplete?q=B6&manufacturer=sporlan"
```

**Example Response:**
```json
{
  "suggestions": [
    {
      "model_number": "B6",
      "manufacturer": "Sporlan Division",
      "product_name": "valve"
    },
    {
      "model_number": "B6F1",
      "manufacturer": "Sporlan Division",
      "product_name": "valve"
    },
    {
      "model_number": "B6P1",
      "manufacturer": "Sporlan Division",
      "product_name": "valve"
    },
    {
      "model_number": "B6S1",
      "manufacturer": "Sporlan Division",
      "product_name": "valve"
    }
  ]
}
```

---

### 4. Product Details

**GET** `/api/v1/products/{product_id}`

Get detailed information about a specific product.

**Parameters:**
- `product_id` (path parameter): Numeric product ID

**Example Request:**
```bash
curl "http://localhost:8000/api/v1/products/6229"
```

**Example Response:**
```json
{
  "product": {
    "id": 6229,
    "model_number": "EVO 201",
    "product_name": "Solenoid valve",
    "series": "Air Conditioning and Commercial Refrigeration",
    "manufacturer": "Danfoss A/S",
    "inlet_connection_type": "ODF",
    "inlet_size_in": 0.375,
    "outlet_connection_type": "ODF",
    "outlet_size_in": 0.375,
    "max_working_pressure_psi": 507.633,
    "max_diff_pressure_psi": null,
    "medium_temp_min_c": -40.0,
    "medium_temp_max_c": 95.0,
    "voltage_ac": 230.0,
    "voltage_dc": null,
    "frequency_hz": 50.0,
    "power_watts": null,
    "cv_value": null,
    "kv_value": 0.27,
    "orifice_size_mm": 3.3,
    "refrigerants": [
      "R134a;R22/R407C;R23;R404A/R507A;R407A;R410A"
    ]
  },
  "compatible_coils": []
}
```

**Error Responses:**

404 - Product not found:
```json
{
  "detail": "Product with ID 99999 not found"
}
```

---

## 🏗️ Architecture

### File Structure

```
api/
├── __init__.py           # Package marker
├── main.py               # FastAPI application and endpoints
└── models.py             # Pydantic models for request/response validation

database/
└── products.db           # SQLite database with product data and matches
```

### Database Schema

The API queries a SQLite database with:
- **855 products** (566 Danfoss, 269 Sporlan, 20 Parker)
- **538 pre-computed matches** for instant responses
- **95 refrigerant types** tracked

Key tables:
- `manufacturers` - Company information
- `products` - Product specifications
- `product_matches` - Pre-computed similarity scores
- `refrigerants` - Refrigerant compatibility
- `valve_coil_compatibility` - Valve-coil pairings

### Matching Algorithm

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

**For Coils:**
- Voltage (±5% tolerance): 40 pts
- Frequency: 30 pts
- Power (±10% tolerance): 20 pts
- Connection compatibility: 10 pts

---

## 🔧 Development

### Run with Auto-Reload

```bash
python3 -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

### Interactive API Documentation

FastAPI provides automatic interactive docs:

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

These docs allow you to:
- Try out API endpoints interactively
- See request/response schemas
- Understand parameter requirements

### Testing Endpoints

```bash
# Health check
curl http://localhost:8000/

# Autocomplete
curl "http://localhost:8000/api/v1/products/autocomplete?q=B6&manufacturer=sporlan"

# Search for equivalents
curl "http://localhost:8000/api/v1/products/search?model_number=B6F1&manufacturer=sporlan&limit=5"

# Get product details
curl "http://localhost:8000/api/v1/products/6229"

# Pretty print JSON responses
curl "..." | python3 -m json.tool
```

### CORS Configuration

CORS is enabled for all origins in development. **Update for production:**

```python
# api/main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],  # Restrict to your frontend domain
    allow_credentials=True,
    allow_methods=["GET"],  # Only allow GET requests
    allow_headers=["*"],
)
```

---

## 📊 Performance

- **Response time:** <100ms for search queries (pre-computed matches)
- **Autocomplete:** <10ms (indexed model numbers)
- **Product details:** <20ms (direct ID lookup)
- **Database size:** ~5MB for 855 products

---

## 🚢 Deployment

### Production Considerations

1. **Database Path:** Update `DB_PATH` in `api/main.py` if needed
2. **CORS:** Restrict allowed origins
3. **Process Manager:** Use supervisor or systemd
4. **Reverse Proxy:** Place behind nginx/caddy
5. **HTTPS:** Enable SSL certificates

### Example: Run with Gunicorn

```bash
pip install gunicorn

gunicorn api.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000
```

### Example: Systemd Service

```ini
[Unit]
Description=Product Matching API
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/path/to/competitor-scraper
ExecStart=/usr/bin/python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

---

## 📝 Example Integration

### Frontend Integration (React)

```javascript
// Search for equivalents
const searchEquivalents = async (modelNumber, manufacturer) => {
  const response = await fetch(
    `http://localhost:8000/api/v1/products/search?` +
    `model_number=${modelNumber}&manufacturer=${manufacturer}&limit=10`
  );
  const data = await response.json();
  return data.danfoss_equivalents;
};

// Autocomplete
const autocomplete = async (query) => {
  const response = await fetch(
    `http://localhost:8000/api/v1/products/autocomplete?q=${query}`
  );
  const data = await response.json();
  return data.suggestions;
};

// Get product details
const getProductDetails = async (productId) => {
  const response = await fetch(
    `http://localhost:8000/api/v1/products/${productId}`
  );
  return await response.json();
};
```

---

## 🐛 Troubleshooting

### "Unable to open database file"

Ensure you're running the API from the project root directory, or update `DB_PATH` in `api/main.py`.

### "Module 'api' not found"

Run the API with: `python3 -m uvicorn api.main:app` from the project root.

### No matches returned

1. Check if the product exists: `GET /api/v1/products/autocomplete?q=<model>`
2. Verify manufacturer name (use lowercase: "sporlan", "parker")
3. Run matching algorithm: `python3 database/compute_matches.py`

### Port already in use

```bash
# Kill existing process
pkill -f uvicorn

# Or use different port
python3 -m uvicorn api.main:app --port 8001
```

---

## 📚 Related Documentation

- [Database Design](docs/DATABASE_DESIGN.md) - Schema and matching algorithm
- [UI/UX Design](docs/UI_UX_DESIGN.md) - Frontend specifications
- [README](README_DATABASE.md) - Database quick start guide

---

## ✅ API Status

**Current Status:** Production-ready MVP

- ✅ Search endpoint implemented
- ✅ Autocomplete implemented
- ✅ Product details endpoint implemented
- ✅ Pre-computed matches (538 matches ready)
- ✅ Error handling
- ✅ Input validation
- ✅ Interactive documentation
- ✅ CORS enabled

**Next Steps:**
1. Build frontend UI (see `docs/UI_UX_DESIGN.md`)
2. Populate `valve_coil_compatibility` table
3. Add caching layer (Redis) for high-traffic scenarios
4. Implement rate limiting for production
