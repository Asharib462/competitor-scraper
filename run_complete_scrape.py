"""
Complete Scraping Script - Scrapes EVERYTHING!

This script will:
1. Discover ALL product URLs from ALL search pages
2. Download complete data for EVERY product
3. Run in parallel for speed
4. Track progress in SQLite
5. Can resume if interrupted

Usage:
  python run_complete_scrape.py

To resume interrupted session:
  python run_complete_scrape.py --resume path/to/session/folder
"""
import argparse
from scrapers.scraping_orchestrator import ScrapingOrchestrator


def main():
    parser = argparse.ArgumentParser(description='Complete competitor data scraping')
    parser.add_argument('--resume', help='Resume from session directory', default=None)
    parser.add_argument('--workers', type=int, default=3, help='Number of parallel workers (default: 3)')
    parser.add_argument('--max-products', type=int, default=100, help='Maximum products to scrape (default: 100, use 0 for unlimited)')
    args = parser.parse_args()

    print("="*70)
    print("COMPLETE SCRAPING SYSTEM")
    print("Scrapes EVERY product from EVERY page")
    print("="*70)
    print()

    orchestrator = ScrapingOrchestrator(
        output_dir="harvested_data",
        max_workers=args.workers
    )

    if args.resume:
        # Resume interrupted session
        print(f"Resuming from: {args.resume}\n")
        orchestrator.resume(args.resume)
    else:
        # New scraping session
        competitor_name = "Parker"
        competitor_url = "https://www.parker.com/us/en/home.html"
        product_name = "RV Refrigeration Solenoid Valve"

        print(f"Competitor: {competitor_name}")
        print(f"URL: {competitor_url}")
        print(f"Product: {product_name}")
        print(f"Workers: {args.workers}")
        print(f"Max Products: {args.max_products if args.max_products > 0 else 'Unlimited'}")
        print()

        orchestrator.max_products = args.max_products if args.max_products > 0 else None
        orchestrator.run_complete_harvest(
            competitor_url=competitor_url,
            competitor_name=competitor_name,
            product_name=product_name
        )

    print("\n✓ DONE!")
    print("\nTo view statistics:")
    print("  sqlite3 <session_dir>/jobs.db 'SELECT status, COUNT(*) FROM products GROUP BY status'")


if __name__ == "__main__":
    main()
