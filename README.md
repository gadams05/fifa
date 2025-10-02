# EA Sports FC 26 Player Data Scraper

A Python web scraper that extracts player data from the EA Sports FC 26 ratings website and stores it in a MySQL database.

## Data Source

- **Homepage**: https://www.ea.com/en/games/ea-sports-fc/ratings
- **Example Player Page**: https://www.ea.com/games/ea-sports-fc/ratings/player-ratings/mohamed-salah/209331

## Features

- **Concurrent Scraping**: Supports multiple parallel scrapers (default: 8) for faster data collection
- **Browser Automation**: Uses Playwright for reliable page loading and JavaScript rendering
- **Smart Rate Limiting**: Configurable delays between requests to avoid overloading EA servers
- **Proxy Support**: Optional proxy rotation with unique ports per scraper
- **Male Players Only**: Automatically filters out female players by detecting women's leagues
- **Resume Capability**: Continue scraping from where you left off with `--continue`
- **Data Validation**: Extracts and validates all player attributes before database insertion
- **Error Logging**: Tracks scraping success/failure in the database
- **Idempotent Updates**: Re-running the scraper updates existing player data

## Database Schema

The database consists of 7 main tables:

### 1. `players`
Core player information including:
- Basic details (ID, name, age, nationality, club, league)
- Position information
- Physical attributes (height, weight, preferred foot, weak foot rating, skill moves)
- Overall rating

### 2. `player_alt_positions`
Alternative positions for each player (e.g., a player who can play RM or RW)

### 3. `player_attributes`
All numeric attributes organized by category:
- **Pace**: acceleration, sprint_speed
- **Shooting**: positioning, finishing, shot_power, long_shots, volleys, penalties
- **Passing**: vision, crossing, free_kick_accuracy, short_passing, long_passing, curve
- **Dribbling**: agility, balance, reactions, ball_control, composure
- **Defending**: interceptions, heading_accuracy, def_awareness, standing_tackle, sliding_tackle
- **Physicality**: jumping, stamina, strength, aggression

### 4. `playstyles`
Master list of all PlayStyles (special abilities) with their descriptions

### 5. `player_playstyles`
Junction table linking players to their PlayStyles

### 6. `player_urls`
Discovered player URLs with tracking metadata:
- URL discovery timestamp
- Last scraped timestamp
- Scrape count

### 7. `scraping_log`
Tracks scraping progress and errors

## Setup Instructions

### 1. Install Dependencies

```bash
# Install Python packages
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
```

### 2. Configure Environment

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env and add your MySQL credentials
# DB_HOST=localhost
# DB_PORT=3306
# DB_USER=root
# DB_PASSWORD=your_password
# DB_NAME=ea_sports_fc26
```

### 3. Setup Database

```bash
# Create database and user (run as MySQL root)
mysql -u root -p < setup_db.sql

# Import the schema
mysql -u fifa -pfifa fifa < schema.sql
```

This will:
- Create a database named `fifa`
- Create a user `fifa` with password `fifa`
- Grant all privileges on the `fifa` database to the `fifa` user
- Import the table schema

## Usage

### Scrape a Single Player

```bash
python main.py --player-url "https://www.ea.com/games/ea-sports-fc/ratings/player-ratings/mohamed-salah/209331"
```

### Scrape All Players

```bash
python main.py --all
```

This will:
1. Load the ratings homepage and paginate through all results
2. Extract all player URLs and save them to `player_urls` table
3. Visit each player page concurrently (8 scrapers by default) and extract data
4. Store the data in the MySQL database
5. Log progress to the `scraping_log` table

### Continue Scraping Unfinished Players

```bash
# Resume scraping only players that have never been scraped
python main.py --continue

# Re-scrape players not updated in the last 30 days
python main.py --continue --days 30
```

This is useful for:
- Resuming after an interrupted scraping session
- Re-scraping failed players after fixing bugs
- Updating stale player data

### Limit Number of Players

```bash
# Scrape only the first 100 players
python main.py --all --limit 100

# Continue scraping up to 50 unfinished players
python main.py --continue --limit 50
```

## Configuration

The scraper respects the following environment variables in `.env`:

```bash
# Database
DB_HOST=localhost
DB_PORT=3306
DB_USER=fifa
DB_PASSWORD=your_password
DB_NAME=fifa

# Scraping behavior
BASE_URL=https://www.ea.com/games/ea-sports-fc/ratings?gender=0
MAX_CONCURRENT=8          # Number of parallel scrapers (default: 5)

# Rate limiting
DELAY_BETWEEN_REQUESTS=1  # Base delay in seconds (default: 3)
MIN_DELAY=1               # Minimum random delay (default: 2)
MAX_DELAY=2               # Maximum random delay (default: 5)

# Filtering
MALE_PLAYERS_ONLY=true    # Set to false to include all players

# Proxy (optional)
PROXY_CONNECTION=http://user:pass@proxy.example.com:8000
```

### Key Configuration Notes

**Concurrent Scraping**: The scraper uses multiple browser instances in parallel for faster data collection. Each scraper gets a unique proxy port (8001-8010) if proxy is configured.

**Rate Limiting**: Randomized delays between requests help:
- Avoid overloading EA's servers
- Prevent rate limiting or IP blocking
- Be a respectful web scraper

**Male Players Only**: By default, the scraper filters out female players by detecting women's leagues (WSL, NWSL, Liga F, GPFBL, etc.). Set `MALE_PLAYERS_ONLY=false` to scrape all players.

**Proxy Support**: Optional proxy configuration for rotating IPs. Each concurrent scraper uses a unique port (base_port + scraper_index + 1).

## Requirements

- Python 3.8+
- MySQL 8.0+
- Playwright (Chromium browser)

## Database Backup & Restore

### Create a Backup

```bash
mysqldump -u fifa -p --no-tablespaces fifa > backup_fifa_db.sql
```

### Restore from Backup

```bash
mysql -u fifa -p fifa < backup_fifa_db.sql
```

## Project Structure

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
├── CLAUDE.md               # Claude Code instructions
└── README.md               # This file
```
