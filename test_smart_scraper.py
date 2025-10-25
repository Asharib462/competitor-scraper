"""
Test script for Smart Scraper - No API keys needed!
"""
from scrapers.smart_scraper import SmartScraper


def main():
    # Test configuration
    competitor_url = "https://www.parker.com"
    product_name = "solenoid valve"

    print("=" * 70)
    print("Smart Scraper Test (No API keys required!)")
    print("=" * 70)
    print(f"Target: {competitor_url}")
    print(f"Product: {product_name}")
    print(f"Max products: 5")
    print("=" * 70)
    print()

    # Initialize smart scraper (headless=False to watch it work)
    scraper = SmartScraper(headless=False)

    try:
        # Run scraping
        products = scraper.scrape(
            competitor_url=competitor_url,
            product_name=product_name,
            max_products=5
        )

        # Display results
        print("\n" + "=" * 70)
        print(f"RESULTS: Found {len(products)} products")
        print("=" * 70)

        for i, product in enumerate(products, 1):
            print(f"\n--- Product {i} ---")
            print(f"Name: {product.get('name', 'N/A')}")
            print(f"Model: {product.get('model', 'N/A')}")
            print(f"URL: {product.get('url', 'N/A')[:80]}...")

            specs = product.get('specifications', {})
            if specs:
                print(f"Specifications ({len(specs)} found):")
                for key, value in list(specs.items())[:10]:
                    print(f"  • {key}: {value}")
                if len(specs) > 10:
                    print(f"  ... and {len(specs) - 10} more")
            else:
                print("Specifications: None found")

            if product.get('datasheet_url'):
                print(f"Datasheet: {product['datasheet_url']}")

        # Save results
        output_file = "smart_scraper_results.json"
        scraper.save_results(products, output_file)

        print(f"\n✓ Full results saved to: {output_file}")

    except Exception as e:
        print(f"\n✗ Error during scraping: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
