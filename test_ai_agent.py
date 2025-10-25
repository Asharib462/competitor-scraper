"""
Test script for AI Agent Scraper.
This demonstrates the autonomous scraping capability.
"""
import os
from scrapers.ai_agent_scraper import AIAgentScraper


def main():
    # Check for API key
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY environment variable not set!")
        print("\nPlease set your API key:")
        print("  export ANTHROPIC_API_KEY='your-api-key-here'")
        print("\nOr create a .env file with:")
        print("  ANTHROPIC_API_KEY=your-api-key-here")
        return

    # Test configuration
    competitor_url = "https://www.parker.com"
    product_name = "solenoid valve"

    print("=" * 70)
    print("AI Agent Scraper Test")
    print("=" * 70)
    print(f"Target: {competitor_url}")
    print(f"Product: {product_name}")
    print(f"Max products: 3")
    print("=" * 70)
    print()

    # Initialize AI agent (headless=False to watch it work!)
    agent = AIAgentScraper(api_key=api_key, headless=False)

    try:
        # Run autonomous scraping
        products = agent.scrape(
            competitor_url=competitor_url,
            product_name=product_name,
            max_products=3
        )

        # Display results
        print("\n" + "=" * 70)
        print(f"RESULTS: Found {len(products)} products")
        print("=" * 70)

        for i, product in enumerate(products, 1):
            print(f"\n--- Product {i} ---")
            print(f"Name: {product.get('name', 'N/A')}")
            print(f"Model: {product.get('model', 'N/A')}")
            print(f"URL: {product.get('url', 'N/A')}")

            specs = product.get('specifications', {})
            if specs:
                print(f"Specifications ({len(specs)} found):")
                for key, value in list(specs.items())[:10]:
                    print(f"  • {key}: {value}")
                if len(specs) > 10:
                    print(f"  ... and {len(specs) - 10} more")
            else:
                print("Specifications: None found")

        # Save results
        output_file = "ai_agent_results.json"
        agent.save_results(products, output_file)

        print(f"\n✓ Full results saved to: {output_file}")

    except Exception as e:
        print(f"\n✗ Error during scraping: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
