#!/bin/bash
set -e

echo "=========================================="
echo "  Product Matching Platform - Starting"
echo "=========================================="

# Algorithm version - increment this when matching algorithm changes
ALGO_VERSION="2.3.0"
VERSION_FILE="/app/database/.algo_version"

# Copy pre-built database from seed location if volume is empty
# (Docker volume mounts hide files copied during build, so we keep a copy in /app/database_seed)
if [ ! -f /app/database/products.db ] && [ -f /app/database_seed/products.db ]; then
    echo ""
    echo "[0/4] Seeding database volume from pre-built database..."
    cp /app/database_seed/products.db /app/database/products.db
    cp /app/database_seed/schema.sql /app/database/schema.sql 2>/dev/null || true
    echo "$ALGO_VERSION" > "$VERSION_FILE"
    echo "      Database seeded successfully!"
fi

# Check if database exists, if not, set it up
if [ ! -f /app/database/products.db ]; then
    echo ""
    echo "[1/4] Database not found. Running initial setup..."
    echo "      This may take ~2 minutes on first run."
    echo ""
    python3 setup_database.py > /dev/null 2>&1
    echo "$ALGO_VERSION" > "$VERSION_FILE"
    echo ""
    echo "[1/4] Database setup complete!"
else
    echo ""
    echo "[1/4] Database already exists. Checking algorithm version..."

    # Check if we need to recompute matches due to algorithm update
    CURRENT_VERSION=""
    if [ -f "$VERSION_FILE" ]; then
        CURRENT_VERSION=$(cat "$VERSION_FILE")
    fi

    if [ "$CURRENT_VERSION" != "$ALGO_VERSION" ]; then
        echo "      Algorithm version changed ($CURRENT_VERSION -> $ALGO_VERSION)"
        echo "      Recomputing product matches with improved algorithm..."
        python3 database/compute_matches.py > /dev/null 2>&1
        echo "$ALGO_VERSION" > "$VERSION_FILE"
        echo "      Matches recomputed!"
    else
        echo "      Algorithm version is current ($ALGO_VERSION). Skipping recomputation."
    fi
fi

# Run database migrations
echo ""
echo "[2/4] Running database migrations..."
python3 -c "
import sqlite3
conn = sqlite3.connect('/app/database/products.db')
cursor = conn.cursor()

# Add product_code and type_designation columns if not exists
cursor.execute(\"PRAGMA table_info(products)\")
columns = [col[1] for col in cursor.fetchall()]
needs_migration = False

if 'product_code' not in columns:
    print('      Adding product_code column...')
    cursor.execute('ALTER TABLE products ADD COLUMN product_code TEXT')
    needs_migration = True

if 'type_designation' not in columns:
    print('      Adding type_designation column...')
    cursor.execute('ALTER TABLE products ADD COLUMN type_designation TEXT')
    needs_migration = True

# Filter drier specific columns
if 'outlet_size_mm' not in columns:
    print('      Adding outlet_size_mm column...')
    cursor.execute('ALTER TABLE products ADD COLUMN outlet_size_mm REAL')
    needs_migration = True

if 'connection_size' not in columns:
    print('      Adding connection_size column...')
    cursor.execute('ALTER TABLE products ADD COLUMN connection_size TEXT')
    needs_migration = True

if 'connection_solder_size_in' not in columns:
    print('      Adding connection_solder_size_in column...')
    cursor.execute('ALTER TABLE products ADD COLUMN connection_solder_size_in REAL')
    needs_migration = True

if 'connection_weld_size_in' not in columns:
    print('      Adding connection_weld_size_in column...')
    cursor.execute('ALTER TABLE products ADD COLUMN connection_weld_size_in REAL')
    needs_migration = True

if 'filter_application' not in columns:
    print('      Adding filter_application column...')
    cursor.execute('ALTER TABLE products ADD COLUMN filter_application TEXT')
    needs_migration = True

if needs_migration:
    conn.commit()
    print('      Columns added. Running Danfoss migration...')
    conn.close()

    # Run migration script to fix existing data
    import subprocess
    subprocess.run(['python3', 'database/migrate_danfoss_columns.py'], check=True)

    # Recompute matches
    print('      Recomputing matches...')
    subprocess.run(['python3', '-m', 'database.compute_matches', 'database/products.db'], check=True)
    print('      Migration complete!')
else:
    print('      No migrations needed.')
    conn.close()
"

echo ""
echo "[3/4] Starting Backend API on port 8001..."
python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8001 &
API_PID=$!

# Wait for API to be ready
echo "      Waiting for API to be ready..."
sleep 3

echo ""
echo "[4/4] Starting Frontend server on port 8000..."
echo ""
echo "=========================================="
echo "  Services Ready!"
echo "  - Frontend: http://localhost:8000/spec-search.html"
echo "  - API:      http://localhost:8001"
echo "  - API Docs: http://localhost:8001/docs"
echo "=========================================="
echo ""

# Start frontend in foreground (keeps container running)
cd /app/frontend && python3 -m http.server 8000

