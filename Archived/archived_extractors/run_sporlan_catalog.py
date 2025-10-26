"""
Sporlan Catalog Scraper - Refrigeration & AC Solenoid Valves

Scrapes directly from Sporlan Division catalog (no search needed).
Targets only refrigeration and air conditioning solenoid valves.

Usage:
  python run_sporlan_catalog.py --max-products 100 --workers 3
"""
import argparse
from scrapers.catalog_scraper import CatalogScraper


def main():
    parser = argparse.ArgumentParser(description='Sporlan catalog scraping for refrigeration valves')
    parser.add_argument('--max-products', type=int, default=100, help='Maximum products to scrape')
    parser.add_argument('--workers', type=int, default=3, help='Number of parallel workers')
    args = parser.parse_args()

    print("="*70)
    print("SPORLAN REFRIGERATION CATALOG SCRAPER")
    print("Targets: Refrigeration & Air Conditioning Solenoid Valves")
    print("="*70)
    print()

    # Sporlan Division - Refrigeration specific
    catalog_url = "https://www.parker.com/us/en/divisions/sporlan-division.html"

    scraper = CatalogScraper(
        output_dir="harvested_data",
        max_workers=args.workers
    )

    scraper.max_products = args.max_products if args.max_products > 0 else None

    # Keywords to filter for refrigeration/AC products
    keywords = ['refrigeration', 'air conditioning', 'hvac', 'refrigerant', 'cooling']

    scraper.run_catalog_harvest(
        catalog_url=catalog_url,
        competitor_name="Parker_Sporlan",
        product_category="Refrigeration_Solenoid_Valves",
        category_keywords=keywords
    )

    print("\n✓ DONE!")


if __name__ == "__main__":
    main()
