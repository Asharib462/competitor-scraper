# Solenoid Data Extractor - Setup Guide

## Overview
This tool uses Claude API to intelligently extract solenoid valve and coil specifications from any PDF catalog.

## Features
- **Generic & Intelligent**: Works with any manufacturer's catalog
- **Comprehensive Extraction**: Captures all solenoid valve/coil specs, operating parameters, technical details
- **Multi-PDF Processing**: Process multiple catalogs at once
- **Excel Export**: Structured output ready for analysis

## Setup

### 1. Set Your Anthropic API Key

```bash
export ANTHROPIC_API_KEY='your-api-key-here'
```

To make it permanent, add to your `~/.zshrc` or `~/.bash_profile`:
```bash
echo 'export ANTHROPIC_API_KEY="your-api-key-here"' >> ~/.zshrc
source ~/.zshrc
```

### 2. Run the Extractor

```bash
python extract_solenoid_data.py
```

## How to Process Multiple PDFs

Edit `extract_solenoid_data.py` and modify the `pdf_files` list in the `main()` function:

```python
pdf_files = [
    "catalogs/parker/Catalog-D-1-Reg-Sol-and-3-Way-Heat-Reclaim-Valves.pdf",
    "catalogs/manufacturer2/their-catalog.pdf",
    "catalogs/manufacturer3/another-catalog.pdf",
]
```

## What Gets Extracted

For each solenoid valve/coil found:
- Model/Part Number
- Series/Family
- Type (valve or coil)
- Application
- Connection Type
- Port Sizes
- Cv Factor
- Pressure Ratings (MOPD, MWP)
- Voltage/Electrical Specs
- Compatible Refrigerants
- Capacity Ratings
- Temperature Range
- Materials
- Dimensions
- All other specifications

## Output

Results are saved to: `solenoid_products_extracted.xlsx`

## Notes

- The script automatically chunks large PDFs for processing
- Progress is shown in real-time
- Empty or invalid PDFs are skipped automatically
- All extracted data includes source PDF reference
