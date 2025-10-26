"""
Test script to verify table pagination works for Parker G7 SERIES
"""
import sys
sys.path.append('/Users/dev/Documents/hackathon/competitor-scraper/scrapers')

from scraping_orchestrator import ScrapingOrchestrator
from playwright.sync_api import sync_playwright
import time

def test_table_pagination():
    """Test table pagination on G7 SERIES page."""
    print("="*70)
    print("TABLE PAGINATION TEST - G7 SERIES Solenoid Valves")
    print("="*70)

    # Create a minimal orchestrator instance just to use the methods
    orchestrator = ScrapingOrchestrator(
        competitor_url="https://www.parker.com",
        product_search="G7 SERIES Solenoid Valves",
        output_dir="harvested_data/test_pagination"
    )

    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    page = browser.new_page()
    page.set_viewport_size({"width": 1280, "height": 720})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    })

    try:
        # Navigate directly to G7 product page
        # (We'll use the URL from our previous test)
        g7_url = "https://ph.parker.com/dk/da/product/g7-general-purpose-solenoid-valves"
        print(f"\n🌐 Navigating to G7 page...")
        print(f"  URL: {g7_url}")

        page.goto(g7_url, wait_until="load", timeout=30000)
        time.sleep(5)

        print("\n📊 Extracting ALL products with pagination...")
        print("-" * 70)

        # Use the new method with pagination support
        all_products = orchestrator._extract_all_table_products_with_pagination(page)

        # Show summary
        print("-" * 70)
        print(f"\n✓ TOTAL PRODUCTS FOUND: {len(all_products)}")
        print("="*70)

        if all_products:
            print(f"\nFirst 20 products:")
            for i, product in enumerate(all_products[:20], 1):
                print(f"  [{i}] {product}")

            print(f"\n... and {max(0, len(all_products) - 20)} more products")
        else:
            print("\n⚠ No products found!")

    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()

    finally:
        print("\n🔍 Press Enter to close browser...")
        input()
        page.close()
        browser.close()
        playwright.stop()


if __name__ == "__main__":
    test_table_pagination()
