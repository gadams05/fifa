"""EA Sports FC 26 web scraper package."""

from .player_scraper import PlayerScraper
from .db_manager import DatabaseManager

__all__ = ['PlayerScraper', 'DatabaseManager']
