"""
Quick test script for Parker scraper.
Run this to test the scraper and see what data we can extract.
"""
from scrapers.parker_scraper import ParkerScraper
import json


def main():
    product_name = "solenoid valve"

    print("=" * 60)
    print("Parker Scraper Test")
    print("=" * 60)
    print(f"Searching for: {product_name}")
    print()

    # Initialize scraper (headless=False to see browser in action)
    scraper = ParkerScraper(headless=False)

    try:
        # Run scraper
        products = scraper.scrape(product_name, max_products=3)

        # Display results
        print("\n" + "=" * 60)
        print(f"RESULTS: Found {len(products)} products")
        print("=" * 60)

        for i, product in enumerate(products, 1):
            print(f"\nProduct {i}:")
            print(f"  Name: {product.get('name', 'N/A')}")
            print(f"  Model: {product.get('model', 'N/A')}")
            print(f"  URL: {product.get('url', 'N/A')}")
            print(f"  Specifications: {len(product.get('specifications', {}))} found")
            if product.get('specifications'):
                for key, value in list(product['specifications'].items())[:5]:
                    print(f"    - {key}: {value}")
                if len(product['specifications']) > 5:
                    print(f"    ... and {len(product['specifications']) - 5} more")

        # Save to file
        output_file = "parker_test_results.json"
        scraper.save_results(products, output_file)

        print(f"\nFull results saved to: {output_file}")

    except Exception as e:
        print(f"\nError during scraping: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
