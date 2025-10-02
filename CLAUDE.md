# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This project is a Python web scraper that extracts EA Sports FC 26 player data from the official EA ratings website and stores it in a local MySQL database.

**Data Source**: https://www.ea.com/en/games/ea-sports-fc/ratings

**Example Player Page**: https://www.ea.com/games/ea-sports-fc/ratings/player-ratings/mohamed-salah/209331

## Project Goals

1. Scrape player data from individual player pages on the EA Sports FC ratings site
2. Extract all relevant player attributes, statistics, and metadata
3. Store the data in a structured MySQL database for local analysis

## Architecture

### Components

- **PlayerScraper** (`scraper/player_scraper.py`): Uses Playwright to navigate pages and extract player data
- **DatabaseManager** (`scraper/db_manager.py`): Handles all MySQL database operations
- **Config** (`config.py`): Manages environment variables and configuration settings
- **Main** (`main.py`): Entry point with CLI for running scraper

### Database Schema

The MySQL database consists of 7 tables:
- `players`: Core player information (name, ID, nationality, club, position, physical stats)
- `player_attributes`: All numeric attributes (pace, shooting, passing, dribbling, defending, physicality)
- `player_alt_positions`: Junction table for alternative positions
- `playstyles`: Master list of PlayStyles/abilities
- `player_playstyles`: Junction table linking players to their PlayStyles
- `player_urls`: Discovered URLs with scraping metadata (last_scraped_at, scrape_count, discovered_at)
- `scraping_log`: Tracks scraping progress and errors

### Project Structure

```
fifa/
├── scraper/                  # Scraper package
│   ├── __init__.py
│   ├── player_scraper.py    # Playwright-based scraper
│   └── db_manager.py        # Database operations
├── setup_db.sql             # Database and user creation script
├── schema.sql               # Database schema definition
├── config.py                # Configuration management
├── main.py                  # CLI entry point
├── requirements.txt         # Python dependencies
├── .env.example            # Example environment variables
├── .env                    # Local environment (not in git)
├── CLAUDE.md               # This file
└── README.md               # User documentation
```

## Common Commands

### Setup

```bash
# Install Python dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# Create .env file from example
cp .env.example .env
# Edit .env with your MySQL credentials

# Setup database and user (run as MySQL root)
mysql -u root -p < setup_db.sql

# Initialize schema
mysql -u fifa -pfifa fifa < schema.sql
```

### Running the Scraper

```bash
# Scrape a single player
python main.py --player-url "https://www.ea.com/games/ea-sports-fc/ratings/player-ratings/mohamed-salah/209331"

# Scrape all players from the ratings homepage
python main.py --all

# Continue scraping unfinished/never-scraped players
python main.py --continue

# Re-scrape players not updated in 30 days
python main.py --continue --days 30

# Limit number of players to scrape
python main.py --all --limit 100
python main.py --continue --limit 50
```

## Development Notes

- **Concurrent Scraping**: Uses multiple Playwright browser instances (default: 8) for parallel data collection
- **Browser Automation**: Playwright runs in headless mode with custom user-agents
- **Rate Limiting**: Configurable random delays between requests to avoid overloading EA servers
- **Proxy Support**: Optional proxy rotation with unique ports per scraper (8001-8010)
- **Male Players Only**: By default, filters out female players by detecting women's leagues (including GPFBL)
- **Resume Capability**: The `--continue` flag resumes scraping from `player_urls` table where `last_scraped_at IS NULL`
- **URL Tracking**: All discovered player URLs are saved to `player_urls` table before scraping
- **Error Handling**: Failed scrapes are logged to `scraping_log` with error messages; EA.com has ~393 broken/404 player URLs
- **Thread Safety**: Database operations use locks for concurrent access
- All database operations use parameterized queries to prevent SQL injection
- Player data is inserted with `ON DUPLICATE KEY UPDATE` to allow re-scraping

## Configuration Options (.env)

**Database:**
- `DB_HOST`: Database host (default: localhost)
- `DB_PORT`: Database port (default: 3306)
- `DB_USER`: Database username
- `DB_PASSWORD`: Database password
- `DB_NAME`: Database name

**Scraping Behavior:**
- `BASE_URL`: EA ratings URL with gender filter (default: https://www.ea.com/games/ea-sports-fc/ratings?gender=0)
- `MAX_CONCURRENT`: Number of parallel scrapers (default: 5, recommended: 8)
- `DELAY_BETWEEN_REQUESTS`: Base delay in seconds (default: 3)
- `MIN_DELAY`: Minimum random delay (default: 2)
- `MAX_DELAY`: Maximum random delay (default: 5)
- `MALE_PLAYERS_ONLY`: Filter out female players (default: true)

**Optional:**
- `PROXY_CONNECTION`: Proxy URL (e.g., http://user:pass@proxy.example.com:8000)
  - Each concurrent scraper gets a unique port (base_port + index + 1)
  - Supports ports 8001-8010

**Women's Leagues Filtered:**
The scraper automatically detects and filters these women's leagues when `MALE_PLAYERS_ONLY=true`:
- Barclays Women's Super League
- Liga F, Division 1 Féminine
- Frauen-Bundesliga, GPFBL (Google Pixel Frauen-Bundesliga)
- NWSL, A-League Women
- Liga BPI Mulheres, Liga MX Femenil
- And other major women's leagues

## Database Backup

```bash
# Create backup
mysqldump -u fifa -p --no-tablespaces fifa > backup_fifa_db.sql

# Restore from backup
mysql -u fifa -p fifa < backup_fifa_db.sql
```
