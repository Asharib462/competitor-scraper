# How to Set Up the Database

This guide walks you through the complete process of initializing and populating the product database.

## Prerequisites

- You must be in the `competitor-scraper` directory
- Python virtual environment (`.venv`) must be activated
- All data files must be present in the correct folders

## Step-by-Step Instructions

### 1. Initialize Database (ALWAYS run this first)

Creates the database schema with all 14 tables and seeds initial data.

```powershell
python database/init_db.py
```

**What this does:**
- Creates `database/products.db` (SQLite database)
- Creates 14 tables (manufacturers, products, matches, refrigerants, etc.)
- Seeds 5 manufacturers (Danfoss, Parker, Sporlan, Sanhua, Copeland)
- Seeds 8 refrigerants (R22, R134a, R290, R407C, R410A, R417A, R422D, R424A)

---

### 2. Import Danfoss Products

Import Danfoss solenoid valves and coils from Excel files.

**Import Solenoid Valves:**
```powershell
python database/import_danfoss.py "danfoss_data/Solenoid_Valves extract_06102025.xlsx"
```

**Import Solenoid Coils:**
```powershell
python database/import_danfoss.py "danfoss_data/Updated_Solenoid_coils extract_06102025.xlsx"
```

**Expected Results:**
- ✅ 2,368 Solenoid Valves imported
- ✅ 2,368 Solenoid Coils imported
- **Total: 4,736 Danfoss products**

---

### 3. Import Competitor Products

Import products from competitor manufacturers (Sporlan, Parker, etc.) from JSON files.

**Import Sporlan Products:**
```powershell
python database/import_competitor.py sporlan demo/sporlan_products.json
```

**Import Parker Products (if available):**
```powershell
python database/import_competitor.py parker demo/parker_products.json
```

**Expected Results:**
- ✅ 22 Sporlan products imported
- ✅ 0-20 Parker products imported (if file has data)

---

### 4. Compute Product Matches

Pre-calculate equivalency matches between competitor products and Danfoss products.

```powershell
python database/compute_matches.py
```

**What this does:**
- Analyzes specifications (pressure, voltage, capacity, etc.)
- Calculates similarity scores (0-100)
- Stores top 10 matches per product
- Enables fast search functionality

**Expected Results:**
- ✅ 21 competitor products processed
- ✅ 210 matches stored
- ✅ Database ready for search

---

## Complete Setup Script

Run all steps in sequence:

```powershell
cd "C:\Users\shuvr\Documents\Competetive_scrapper\codes\competitor-scraper"

python database/init_db.py
python database/import_danfoss.py "danfoss_data/Solenoid_Valves extract_06102025.xlsx"
python database/import_danfoss.py "danfoss_data/Updated_Solenoid_coils extract_06102025.xlsx"
python database/import_competitor.py sporlan demo/sporlan_products.json
python database/compute_matches.py
```

---

## Database Status

Check database status at any time:

```powershell
python database/db_status.py
```

This shows:
- Total products imported
- Product counts by manufacturer
- Match statistics
- Data completeness

---

## Troubleshooting

### Database not found error
**Solution:** Make sure you're in the correct directory:
```powershell
cd "C:\Users\shuvr\Documents\Competetive_scrapper\codes\competitor-scraper"
```

### File not found error
**Solution:** Verify data files exist:
- `danfoss_data/Solenoid_Valves extract_06102025.xlsx`
- `danfoss_data/Updated_Solenoid_coils extract_06102025.xlsx`
- `demo/sporlan_products.json`
- `demo/parker_products.json` (optional)

### Division by zero error
**Solution:** Make sure `init_db.py` ran first and products were imported before computing matches.

### Start fresh
Delete and recreate the database:
```powershell
Remove-Item database/products.db
python database/init_db.py
```

---

## Final Database Summary

Once all steps complete:

| Component | Count |
|-----------|-------|
| Danfoss Solenoid Valves | 2,368 |
| Danfoss Solenoid Coils | 2,368 |
| Sporlan Products | 22 |
| Parker Products | 0-20 |
| **Total Products** | **4,758+** |
| Pre-computed Matches | 210+ |
| Manufacturers | 5 |
| Refrigerants | 8 |

---

## Next Steps

After database setup:
1. Start the API: `python run_api.py`
2. Start the frontend: `python -m http.server 9000 --directory frontend`
3. Open browser: `http://localhost:9000`
4. Search for products and view matches

