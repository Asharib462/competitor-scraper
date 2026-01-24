# Competitor Scraper - Product Matching Platform
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Required for opencv
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    # Required for Pillow
    libjpeg-dev \
    zlib1g-dev \
    # Required for pytesseract (OCR)
    tesseract-ocr \
    # Utilities
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create app directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir google-generativeai python-multipart \
    && playwright install chromium \
    && playwright install-deps chromium

# Copy application code
COPY . .

# Copy seed database to a separate location (so it's not hidden by volume mount)
RUN mkdir -p /app/database_seed && \
    cp /app/database_seed/products.db /app/database_seed/products.db 2>/dev/null || \
    cp /app/database/products.db /app/database_seed/products.db 2>/dev/null || true
RUN cp /app/database/schema.sql /app/database_seed/schema.sql 2>/dev/null || true

# Fix line endings and make entrypoint executable
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh && chmod +x /app/docker-entrypoint.sh

# Expose ports (8001=API, 8000=Frontend)
EXPOSE 8000 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
    CMD curl -f http://localhost:8001/ || exit 1

ENTRYPOINT ["/app/docker-entrypoint.sh"]
