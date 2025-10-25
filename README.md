# Competitor Scraping Platform

A flexible CLI tool for scraping competitor product data in the industrial HVAC/refrigeration industry.

## Features

- Search competitor websites for products
- Extract detailed specifications (voltage, pressure, dimensions, etc.)
- Store data in local SQLite database
- Export results to CSV/JSON
- Flexible configuration for different competitors and specifications

## Competitors Supported

- Parker (https://www.parker.com)
- Sporlan (Parker Division)
- Sanhua Europe
- Copeland Alco Controls

## Installation

### Prerequisites
- Python 3.8 or higher
- pip

### Setup

1. Clone the repository:
```bash
cd /path/to/competitor-scraper
```

2. Create virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Initialize database:
```bash
python -m database.db setup
```

## Usage

### Basic Usage

```bash
python scraper.py --competitor parker --product "solenoid valve"
```

### With Specific Specifications

```bash
python scraper.py --competitor parker --product "solenoid valve" --specs voltage,pressure,dimensions
```

### Export Results

```bash
python scraper.py --competitor sanhua --product "solenoid valve" --export csv --output results.csv
```

### List Available Competitors

```bash
python scraper.py --list-competitors
```

### List Available Specifications

```bash
python scraper.py --list-specs
```

## Configuration

### Adding New Competitors

Edit `config/competitors.json` to add new competitor configurations.

### Customizing Specifications

Edit `config/specs.json` to define which specifications to extract.

## Project Structure

```
competitor-scraper/
├── config/              # Configuration files
├── database/            # Database schema and operations
├── scrapers/            # Individual scraper implementations
├── utils/               # Helper utilities
├── scraper.py          # Main CLI entry point
└── PLAN.md             # Detailed project plan
```

## Development

### Running Tests

```bash
pytest tests/
```

### Adding a New Scraper

1. Create new file in `scrapers/` (e.g., `my_competitor_scraper.py`)
2. Inherit from `BaseCompetitorScraper`
3. Implement required methods
4. Add configuration to `config/competitors.json`

## Roadmap

- [x] Phase 1: CLI tool foundation
- [ ] Phase 2: All competitor scrapers
- [ ] Phase 3: Product matching system
- [ ] Phase 4: Web interface

## License

MIT

## Contributing

See PLAN.md for detailed development plans and architecture.
