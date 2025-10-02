"""Main entry point for the EA Sports FC 26 player data scraper."""

import argparse
import asyncio
import logging
import time
from datetime import timedelta
from config import config
from scraper import PlayerScraper, DatabaseManager

import os
from urllib.parse import urlparse, urlunparse

# Set logging level from environment variable (default INFO)
log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(
    level=getattr(logging, log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global progress tracking
progress_stats = {
    'start_time': None,
    'processed': 0,
    'total': 0,
    'scrapers': None  # Track scrapers for status reporting
}


def count_active_scrapers(scrapers: list) -> int:
    """Count how many scrapers are still active (not blocked)."""
    return sum(1 for s in scrapers if not s.is_blocked)


def get_proxy_url_with_port(base_proxy_url: str, scraper_index: int) -> str:
    """
    Modify proxy URL to use a unique port for each scraper.

    Base port (8000) is not used. Valid ports are 8001-8010.
    Scraper index 0 gets port 8001, index 1 gets 8002, etc.

    Args:
        base_proxy_url: Proxy URL with base port (e.g., http://user:pass@dc.oxylabs.io:8000)
        scraper_index: Index of the scraper (0-based)

    Returns:
        Modified proxy URL with unique port
    """
    if not base_proxy_url:
        return None

    parsed = urlparse(base_proxy_url)

    # Calculate new port: base_port + scraper_index + 1
    # If base is 8000, scraper 0 gets 8001, scraper 1 gets 8002, etc.
    base_port = parsed.port if parsed.port else 8000
    new_port = base_port + scraper_index + 1

    # Validate port range (8001-8010)
    if new_port < 8001 or new_port > 8010:
        raise ValueError(f"Scraper index {scraper_index} results in invalid port {new_port}. Valid ports are 8001-8010.")

    # Rebuild netloc with new port
    if parsed.username and parsed.password:
        new_netloc = f"{parsed.username}:{parsed.password}@{parsed.hostname}:{new_port}"
    else:
        new_netloc = f"{parsed.hostname}:{new_port}"

    # Rebuild URL
    modified_url = urlunparse((
        parsed.scheme,
        new_netloc,
        parsed.path,
        parsed.params,
        parsed.query,
        parsed.fragment
    ))

    logger.info(f"Scraper {scraper_index} assigned proxy port {new_port}")
    return modified_url


def log_progress():
    """Log progress statistics every 10 players."""
    if progress_stats['processed'] == 0 or progress_stats['processed'] % 10 != 0:
        return

    elapsed_time = time.time() - progress_stats['start_time']
    avg_time_per_player = elapsed_time / progress_stats['processed']
    remaining_players = progress_stats['total'] - progress_stats['processed']
    estimated_remaining = avg_time_per_player * remaining_players

    logger.info("=" * 80)
    logger.info(f"PROGRESS UPDATE:")
    logger.info(f"  Players processed: {progress_stats['processed']}/{progress_stats['total']}")
    logger.info(f"  Players remaining: {remaining_players}")
    logger.info(f"  Average time per player: {timedelta(seconds=int(avg_time_per_player))}")
    logger.info(f"  Estimated time remaining: {timedelta(seconds=int(estimated_remaining))}")

    # Show scraper status if available
    if progress_stats['scrapers']:
        scrapers = progress_stats['scrapers']
        active_count = count_active_scrapers(scrapers)
        blocked_count = len(scrapers) - active_count
        logger.info(f"  Active scrapers: {active_count}/{len(scrapers)}")
        if blocked_count > 0:
            logger.info(f"  ⚠️  Blocked scrapers: {blocked_count}")

    logger.info("=" * 80)


async def scraper_worker(scraper: PlayerScraper, db_manager: DatabaseManager, url_queue: asyncio.Queue):
    """
    Worker function that pulls URLs from queue and scrapes them.
    Stops when queue is empty or scraper gets blocked.

    Args:
        scraper: Player scraper instance
        db_manager: Database manager instance
        url_queue: Queue of player URLs to scrape
    """
    logger.info(f"Scraper {scraper.scraper_id} worker started")

    while True:
        # Check if this scraper is blocked
        if scraper.is_blocked:
            logger.warning(f"Scraper {scraper.scraper_id} is blocked, stopping worker")
            break

        try:
            # Get URL from queue (with timeout to check for blocking periodically)
            try:
                player_url = await asyncio.wait_for(url_queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                # Check if queue is empty
                if url_queue.empty():
                    logger.info(f"Scraper {scraper.scraper_id} finished - queue empty")
                    break
                continue

            # Scrape the player
            await _scrape_player_internal(player_url, db_manager, scraper)

            # Mark task as done
            url_queue.task_done()

            # Update URL timestamp
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, db_manager.update_url_scraped, player_url)

        except Exception as e:
            logger.error(f"Error in worker {scraper.scraper_id}: {e}")
            # Still mark as done to not block the queue
            url_queue.task_done()

    logger.info(f"Scraper {scraper.scraper_id} worker stopped")


async def _scrape_player_internal(player_url: str, db_manager: DatabaseManager, scraper: PlayerScraper):
    """Internal function to scrape a single player."""
    try:
        # Extract player data
        player_data = await scraper.extract_player_data(player_url)

        if player_data:
            # Save to database (run in executor since it's blocking)
            loop = asyncio.get_event_loop()
            success = await loop.run_in_executor(None, db_manager.insert_player, player_data)

            if success:
                await loop.run_in_executor(
                    None,
                    db_manager.log_scrape_attempt,
                    player_data['basic_info']['player_id'],
                    player_url,
                    'success',
                    None
                )
                logger.info(f"Successfully scraped and saved: {player_url}")
            else:
                await loop.run_in_executor(
                    None,
                    db_manager.log_scrape_attempt,
                    player_data['basic_info']['player_id'],
                    player_url,
                    'error',
                    'Failed to insert into database'
                )
        else:
            # Check if it might be an access denied issue
            error_msg = 'Failed to extract player data'
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                db_manager.log_scrape_attempt,
                None,
                player_url,
                'error',
                error_msg
            )

    except Exception as e:
        logger.error(f"Error scraping {player_url}: {e}")
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            db_manager.log_scrape_attempt,
            None,
            player_url,
            'error',
            str(e)
        )
    finally:
        # Update progress counter
        progress_stats['processed'] += 1
        log_progress()


async def scrape_all_players(limit: int = None):
    """Scrape all players from the ratings website.

    Args:
        limit: Maximum number of players to scrape (None for all)
    """
    logger.info("Starting scraper for all players")
    if config.MALE_PLAYERS_ONLY:
        logger.info("Filtering: Male players only")
    if limit:
        logger.info(f"Limit: Scraping top {limit} players")
    logger.info(f"Max concurrent scrapers: {config.MAX_CONCURRENT}")

    # Initialize components
    db_manager = DatabaseManager(config.db_config)
    db_manager.connect()

    # Create multiple scraper instances for parallel scraping
    # Each scraper gets a unique proxy port (8001, 8002, etc.)
    scrapers = []
    for i in range(config.MAX_CONCURRENT):
        # Get unique proxy URL for this scraper (port 8001 + i)
        proxy_url = get_proxy_url_with_port(config.PROXY_CONNECTION, i)

        scraper = PlayerScraper(
            config.BASE_URL,
            config.DELAY_BETWEEN_REQUESTS,
            config.MIN_DELAY,
            config.MAX_DELAY,
            config.MALE_PLAYERS_ONLY,
            config.WOMENS_LEAGUES,
            proxy_url,
            scraper_id=i
        )
        await scraper.start()
        scrapers.append(scraper)

    try:
        # Get all player URLs (saves to DB page-by-page)
        # Use the first scraper for this
        player_urls = scrapers[0].get_all_player_urls(db_manager=db_manager)
        logger.info(f"Found {len(player_urls)} players total")

        # Apply limit if specified
        if limit:
            player_urls = player_urls[:limit]
            logger.info(f"Scraping top {len(player_urls)} players")

        # Initialize progress tracking
        progress_stats['start_time'] = time.time()
        progress_stats['processed'] = 0
        progress_stats['total'] = len(player_urls)
        progress_stats['scrapers'] = scrapers

        # Create queue and add all URLs to it
        url_queue = asyncio.Queue()
        for player_url in player_urls:
            await url_queue.put(player_url)

        logger.info(f"Added {len(player_urls)} players to queue")

        # Start worker tasks for each scraper
        worker_tasks = []
        for scraper in scrapers:
            task = asyncio.create_task(scraper_worker(scraper, db_manager, url_queue))
            worker_tasks.append(task)

        # Run all workers concurrently
        logger.info(f"Starting {len(scrapers)} concurrent workers...")
        await asyncio.gather(*worker_tasks, return_exceptions=True)

        # Wait for queue to be fully processed
        await url_queue.join()

        # Final summary
        total_time = time.time() - progress_stats['start_time']
        logger.info("=" * 80)
        logger.info("SCRAPING COMPLETED SUCCESSFULLY!")
        logger.info(f"  Total players processed: {progress_stats['processed']}")
        logger.info(f"  Total time elapsed: {timedelta(seconds=int(total_time))}")
        logger.info(f"  Average time per player: {timedelta(seconds=int(total_time / max(progress_stats['processed'], 1)))}")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error during scraping: {e}")

    finally:
        for scraper in scrapers:
            await scraper.stop()
        db_manager.disconnect()


async def scrape_single_player(player_url: str):
    """
    Scrape a single player.

    Args:
        player_url: URL of the player page
    """
    logger.info(f"Starting scraper for single player: {player_url}")
    if config.MALE_PLAYERS_ONLY:
        logger.info("Note: Male player filter is enabled but not applied to single player scrapes")

    # Initialize components
    db_manager = DatabaseManager(config.db_config)
    db_manager.connect()

    scraper = PlayerScraper(
        config.BASE_URL,
        config.DELAY_BETWEEN_REQUESTS,
        config.MIN_DELAY,
        config.MAX_DELAY,
        False,  # Don't filter when scraping a specific player URL
        config.WOMENS_LEAGUES,
        config.PROXY_CONNECTION
    )
    await scraper.start()

    try:
        await _scrape_player_internal(player_url, db_manager, scraper)
        logger.info("Scraping completed successfully")

    except Exception as e:
        logger.error(f"Error during scraping: {e}")

    finally:
        await scraper.stop()
        db_manager.disconnect()


async def continue_scraping(days_old: int = None, limit: int = None):
    """
    Continue scraping players from discovered URLs that haven't been scraped recently.

    Args:
        days_old: If specified, re-scrape players not updated in X days.
                 If None, only scrape players that have never been scraped.
        limit: Maximum number of players to scrape (None for all)
    """
    logger.info("Starting continue scraping mode")
    if days_old:
        logger.info(f"Re-scraping players not updated in {days_old} days")
    else:
        logger.info("Scraping only players that have never been scraped")
    if config.MALE_PLAYERS_ONLY:
        logger.info("Filtering: Male players only")
    if limit:
        logger.info(f"Limit: Scraping up to {limit} players")
    logger.info(f"Max concurrent scrapers: {config.MAX_CONCURRENT}")

    # Initialize components
    db_manager = DatabaseManager(config.db_config)
    db_manager.connect()

    # Create multiple scraper instances for parallel scraping
    # Each scraper gets a unique proxy port (8001, 8002, etc.)
    scrapers = []
    for i in range(config.MAX_CONCURRENT):
        # Get unique proxy URL for this scraper (port 8001 + i)
        proxy_url = get_proxy_url_with_port(config.PROXY_CONNECTION, i)

        scraper = PlayerScraper(
            config.BASE_URL,
            config.DELAY_BETWEEN_REQUESTS,
            config.MIN_DELAY,
            config.MAX_DELAY,
            config.MALE_PLAYERS_ONLY,
            config.WOMENS_LEAGUES,
            proxy_url,
            scraper_id=i
        )
        await scraper.start()
        scrapers.append(scraper)

    try:
        # Get URLs that need to be scraped
        player_urls = db_manager.get_urls_to_scrape(days_old=days_old)

        if not player_urls:
            logger.info("No URLs found that need scraping")
            return

        logger.info(f"Found {len(player_urls)} players to scrape")

        # Apply limit if specified
        if limit:
            player_urls = player_urls[:limit]
            logger.info(f"Scraping up to {len(player_urls)} players")

        # Initialize progress tracking
        progress_stats['start_time'] = time.time()
        progress_stats['processed'] = 0
        progress_stats['total'] = len(player_urls)
        progress_stats['scrapers'] = scrapers

        # Create queue and add all URLs to it
        url_queue = asyncio.Queue()
        for player_url in player_urls:
            await url_queue.put(player_url)

        logger.info(f"Added {len(player_urls)} players to queue")

        # Start worker tasks for each scraper
        worker_tasks = []
        for scraper in scrapers:
            task = asyncio.create_task(scraper_worker(scraper, db_manager, url_queue))
            worker_tasks.append(task)

        # Run all workers concurrently
        logger.info(f"Starting {len(scrapers)} concurrent workers...")
        await asyncio.gather(*worker_tasks, return_exceptions=True)

        # Wait for queue to be fully processed
        await url_queue.join()

        # Final summary
        total_time = time.time() - progress_stats['start_time']
        logger.info("=" * 80)
        logger.info("SCRAPING COMPLETED SUCCESSFULLY!")
        logger.info(f"  Total players processed: {progress_stats['processed']}")
        logger.info(f"  Total time elapsed: {timedelta(seconds=int(total_time))}")
        logger.info(f"  Average time per player: {timedelta(seconds=int(total_time / max(progress_stats['processed'], 1)))}")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error during continue scraping: {e}")

    finally:
        for scraper in scrapers:
            await scraper.stop()
        db_manager.disconnect()


def main():
    """Main function with CLI argument parsing."""
    parser = argparse.ArgumentParser(
        description='Scrape EA Sports FC 26 player data'
    )
    parser.add_argument(
        '--player-url',
        type=str,
        help='URL of a specific player to scrape'
    )
    parser.add_argument(
        '--all',
        action='store_true',
        help='Scrape all players from the ratings website'
    )
    parser.add_argument(
        '--limit',
        type=int,
        help='Maximum number of players to scrape (use with --all)'
    )
    parser.add_argument(
        '--continue',
        dest='continue_scraping',
        action='store_true',
        help='Continue scraping players from discovered URLs that haven\'t been scraped recently'
    )
    parser.add_argument(
        '--days',
        type=int,
        help='With --continue: re-scrape players not updated in X days (default: only never-scraped players)'
    )

    args = parser.parse_args()

    if args.player_url:
        asyncio.run(scrape_single_player(args.player_url))
    elif args.all:
        asyncio.run(scrape_all_players(limit=args.limit))
    elif args.continue_scraping:
        asyncio.run(continue_scraping(days_old=args.days, limit=args.limit))
    else:
        logger.error("Please specify --player-url, --all, or --continue")
        parser.print_help()


if __name__ == '__main__':
    main()
