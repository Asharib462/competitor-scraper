#!/bin/bash
set -e

echo "=========================================="
echo "  Product Matching Platform - Starting"
echo "=========================================="

# Check if database exists, if not, set it up
if [ ! -f /app/database/products.db ]; then
    echo ""
    echo "[1/3] Database not found. Running initial setup..."
    echo "      This may take ~2 minutes on first run."
    echo ""
    python3 setup_database.py
    echo ""
    echo "[1/3] Database setup complete!"
else
    echo ""
    echo "[1/3] Database already exists. Skipping setup."
fi

echo ""
echo "[2/3] Starting Backend API on port 8001..."
python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8001 &
API_PID=$!

# Wait for API to be ready
echo "      Waiting for API to be ready..."
sleep 3

echo ""
echo "[3/3] Starting Frontend server on port 8000..."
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
