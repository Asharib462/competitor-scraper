#!/bin/bash
# Start Product Matching API

echo "Starting Product Matching API..."
echo "API will be available at: http://localhost:8000"
echo "Interactive docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop"
echo ""

python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
