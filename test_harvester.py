"""
Test script for Data Harvester.
Downloads ALL data from all pages - complete harvest!
"""
from scrapers.data_harvester import DataHarvester


def main():
    print("=" * 70)
    print("DATA HARVESTER - Complete Competitor Data Collection")
    print("=" * 70)
    print()

    # Configuration
    competitor_name = "Parker"
    competitor_url = "https://www.parker.com"
    product_name = "solenoid valve"
    max_pages = 3  # Start with 3 pages for testing (change to None for ALL pages)
    max_products = 10  # Limit products for testing (change to None for ALL products)

    print(f"Competitor: {competitor_name}")
    print(f"URL: {competitor_url}")
    print(f"Product: {product_name}")
    print(f"Max pages: {max_pages} (set to None for unlimited)")
    print(f"Max products: {max_products} (set to None for unlimited)")
    print()
    print("=" * 70)
    print()

    # Initialize harvester
    harvester = DataHarvester(
        output_dir="harvested_data",
        headless=False  # Watch it work!
    )

    # Run complete harvest
    try:
        session_dir = harvester.harvest(
            competitor_url=competitor_url,
            competitor_name=competitor_name,
            product_name=product_name,
            max_pages=max_pages,
            max_products=max_products
        )

        if session_dir:
            print(f"\n✓ SUCCESS! All data harvested to: {session_dir}")
            print(f"\nNext steps:")
            print(f"1. Review downloaded files in: {session_dir}")
            print(f"2. Check manifest.json for complete inventory")
            print(f"3. Parse HTML files to extract specifications")
            print(f"4. Review PDFs for detailed technical specs")
        else:
            print("\n✗ Harvest failed - no products found")

    except Exception as e:
        print(f"\n✗ Error during harvest: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
