"""Configuration settings for the EA Sports FC 26 scraper."""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Configuration class for database and scraping settings."""

    # Database settings
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = int(os.getenv('DB_PORT', 3306))
    DB_USER = os.getenv('DB_USER', 'root')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')
    DB_NAME = os.getenv('DB_NAME', 'ea_sports_fc26')

    # Scraping settings
    BASE_URL = os.getenv('BASE_URL', 'https://www.ea.com/en/games/ea-sports-fc/ratings')
    DELAY_BETWEEN_REQUESTS = float(os.getenv('DELAY_BETWEEN_REQUESTS', 3))
    MIN_DELAY = float(os.getenv('MIN_DELAY', 2))
    MAX_DELAY = float(os.getenv('MAX_DELAY', 5))
    MAX_CONCURRENT = int(os.getenv('MAX_CONCURRENT', 5))
    MALE_PLAYERS_ONLY = os.getenv('MALE_PLAYERS_ONLY', 'true').lower() == 'true'
    PROXY_CONNECTION = os.getenv('PROXY_CONNECTION', None)  # e.g., 'http://proxy.example.com:8080'

    # Women's leagues to filter out when MALE_PLAYERS_ONLY is True
    WOMENS_LEAGUES = [
        'Barclays Women\'s Super League',
        'Liga F',
        'Division 1 Féminine',
        'Frauen-Bundesliga',
        'GPFBL',  # Google Pixel Frauen-Bundesliga (abbreviated)
        'NWSL',
        'Women\'s Super League',
        'A-League Women',
        'Google Pixel Frauen-Bundesliga',
        'Liga BPI Mulheres',
        'Liga MX Femenil'
    ]

    @property
    def db_config(self):
        """Return database configuration dictionary."""
        return {
            'host': self.DB_HOST,
            'port': self.DB_PORT,
            'user': self.DB_USER,
            'password': self.DB_PASSWORD,
            'database': self.DB_NAME
        }


# Create a global config instance
config = Config()
