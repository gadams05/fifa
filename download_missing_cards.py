"""
Download missing player card images using Playwright
"""

import os
import sys
import argparse
import mysql.connector
from config import Config
from playwright.sync_api import sync_playwright
import time

# Database connection
def get_db_connection():
    """Create and return a database connection"""
    return mysql.connector.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME
    )

def get_missing_cards():
    """Find all players that are missing card images"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Get all players
    cursor.execute("""
        SELECT p.player_id,
               CONCAT(p.first_name, ' ', p.last_name) as player_name,
               pu.player_url
        FROM players p
        LEFT JOIN player_urls pu ON p.player_id = pu.player_id
        WHERE pu.player_url IS NOT NULL
    """)

    all_players = cursor.fetchall()
    cursor.close()
    conn.close()

    # Check which ones are missing cards
    missing_cards = []
    cards_dir = "assets/cards"

    for player in all_players:
        card_path = f"{cards_dir}/{player['player_id']}.png"
        if not os.path.exists(card_path):
            missing_cards.append(player)

    return missing_cards

def download_card_image(page, player_url, player_id, output_dir="assets/cards"):
    """Download player card image from EA website"""
    try:
        # Navigate to player page - use domcontentloaded like the main scraper
        print(f"  Loading page: {player_url}")
        page.goto(player_url, wait_until="domcontentloaded", timeout=30000)

        output_path = f"{output_dir}/{player_id}.png"

        # Follow the exact same logic as the main scraper
        try:
            # 1. Try finding the ut-item web component (new card format)
            card_element = page.locator('ut-item').first
            if card_element.count() > 0:
                card_element.screenshot(path=output_path)
                print(f"  ✓ Card saved using ut-item selector")
            else:
                # 2. Try finding img with common card-related attributes (legacy format)
                card_element = page.locator('img[src*="rating"], img[alt*="rating"], canvas').first
                if card_element.count() > 0:
                    card_element.screenshot(path=output_path)
                    print(f"  ✓ Card saved using rating selector")
                else:
                    # 3. Fallback: Look for any prominent img element on the page
                    card_element = page.locator('img').first
                    if card_element.count() > 0:
                        card_element.screenshot(path=output_path)
                        print(f"  ✓ Card saved using fallback img selector")
                    else:
                        # Final fallback: screenshot h1 section
                        print(f"  ⚠️  Using final fallback (h1)")
                        page.locator('h1').first.screenshot(path=output_path)
        except Exception as e:
            print(f"  ❌ Error capturing card element: {e}")
            return False

        # Verify the file was created and is not too small
        if os.path.exists(output_path):
            file_size = os.path.getsize(output_path)
            if file_size < 50000:  # Less than 50KB
                print(f"  ⚠️  Card image too small ({file_size} bytes), might be incomplete")
                os.remove(output_path)
                return False
            else:
                print(f"  ✅ Downloaded card ({file_size} bytes)")
                return True

        return False

    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False

def main():
    """Main function to download missing cards"""
    parser = argparse.ArgumentParser(description="Download missing player card images")
    parser.add_argument('--yes', '-y', action='store_true', help='Skip confirmation prompt')
    parser.add_argument('--limit', '-l', type=int, help='Limit number of cards to download')
    args = parser.parse_args()

    print("Finding players with missing cards...")
    missing_cards = get_missing_cards()

    print(f"\nFound {len(missing_cards)} players missing card images")

    if len(missing_cards) == 0:
        print("No missing cards to download!")
        return

    # Apply limit if specified
    if args.limit:
        missing_cards = missing_cards[:args.limit]
        print(f"Limiting to first {args.limit} players")

    # Show first 10
    print("\nFirst 10 missing cards:")
    for player in missing_cards[:10]:
        print(f"  - {player['player_name']} (ID: {player['player_id']})")

    # Ask for confirmation unless --yes flag is provided
    if not args.yes:
        response = input(f"\nDownload cards for all {len(missing_cards)} players? (y/n): ")
        if response.lower() != 'y':
            print("Cancelled.")
            return

    # Download cards using Playwright
    print("\nStarting download...")
    successful = 0
    failed = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        )
        page = context.new_page()

        for i, player in enumerate(missing_cards, 1):
            print(f"\n[{i}/{len(missing_cards)}] {player['player_name']} (ID: {player['player_id']})")

            if download_card_image(page, player['player_url'], player['player_id']):
                successful += 1
            else:
                failed += 1

            # Small delay between requests
            time.sleep(1)

        browser.close()

    print(f"\n{'='*60}")
    print(f"Download complete!")
    print(f"  ✅ Successful: {successful}")
    print(f"  ❌ Failed: {failed}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
