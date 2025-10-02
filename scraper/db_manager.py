"""Database manager for storing player data."""

import mysql.connector
from mysql.connector import Error
from typing import Dict, List, Optional
import logging
import threading

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database connections and operations for player data."""

    def __init__(self, db_config: Dict[str, str]):
        """
        Initialize database manager.

        Args:
            db_config: Dictionary with database connection parameters
        """
        self.db_config = db_config
        self.connection = None
        self._lock = threading.Lock()  # Thread-safe operations

    def connect(self):
        """Establish database connection."""
        try:
            self.connection = mysql.connector.connect(**self.db_config)
            if self.connection.is_connected():
                logger.info("Successfully connected to MySQL database")
        except Error as e:
            logger.error(f"Error connecting to MySQL: {e}")
            raise

    def disconnect(self):
        """Close database connection."""
        if self.connection and self.connection.is_connected():
            self.connection.close()
            logger.info("Database connection closed")

    def insert_player(self, player_data: Dict) -> bool:
        """
        Insert or update player data.

        Args:
            player_data: Dictionary containing all player information

        Returns:
            bool: True if successful, False otherwise
        """
        with self._lock:
            if not self.connection or not self.connection.is_connected():
                self.connect()

            try:
                cursor = self.connection.cursor()

                # Insert basic player info
                player_query = """
                    INSERT INTO players (
                        player_id, first_name, last_name, overall_rating, position,
                        age, nationality, league, club, height_cm, height_display,
                        weight_kg, weight_display, preferred_foot, weak_foot, skill_moves,
                        card_image_path
                    ) VALUES (
                        %(player_id)s, %(first_name)s, %(last_name)s, %(overall_rating)s,
                        %(position)s, %(age)s, %(nationality)s, %(league)s, %(club)s,
                        %(height_cm)s, %(height_display)s, %(weight_kg)s, %(weight_display)s,
                        %(preferred_foot)s, %(weak_foot)s, %(skill_moves)s, %(card_image_path)s
                    )
                    ON DUPLICATE KEY UPDATE
                        first_name = VALUES(first_name),
                        last_name = VALUES(last_name),
                        overall_rating = VALUES(overall_rating),
                        position = VALUES(position),
                        age = VALUES(age),
                        nationality = VALUES(nationality),
                        league = VALUES(league),
                        club = VALUES(club),
                        height_cm = VALUES(height_cm),
                        height_display = VALUES(height_display),
                        weight_kg = VALUES(weight_kg),
                        weight_display = VALUES(weight_display),
                        preferred_foot = VALUES(preferred_foot),
                        weak_foot = VALUES(weak_foot),
                        skill_moves = VALUES(skill_moves),
                        card_image_path = VALUES(card_image_path),
                        updated_at = CURRENT_TIMESTAMP
                """
                cursor.execute(player_query, player_data['basic_info'])

                # Insert attributes
                if 'attributes' in player_data:
                    attr_data = {'player_id': player_data['basic_info']['player_id']}
                    attr_data.update(player_data['attributes'])

                    attr_query = """
                        INSERT INTO player_attributes (
                            player_id, pace, acceleration, sprint_speed,
                            shooting, positioning, finishing, shot_power, long_shots, volleys, penalties,
                            passing, vision, crossing, free_kick_accuracy, short_passing, long_passing, curve,
                            dribbling, agility, balance, reactions, ball_control, dribbling_skill, composure,
                            defending, interceptions, heading_accuracy, def_awareness, standing_tackle, sliding_tackle,
                            physicality, jumping, stamina, strength, aggression
                        ) VALUES (
                            %(player_id)s, %(pace)s, %(acceleration)s, %(sprint_speed)s,
                            %(shooting)s, %(positioning)s, %(finishing)s, %(shot_power)s, %(long_shots)s, %(volleys)s, %(penalties)s,
                            %(passing)s, %(vision)s, %(crossing)s, %(free_kick_accuracy)s, %(short_passing)s, %(long_passing)s, %(curve)s,
                            %(dribbling)s, %(agility)s, %(balance)s, %(reactions)s, %(ball_control)s, %(dribbling_skill)s, %(composure)s,
                            %(defending)s, %(interceptions)s, %(heading_accuracy)s, %(def_awareness)s, %(standing_tackle)s, %(sliding_tackle)s,
                            %(physicality)s, %(jumping)s, %(stamina)s, %(strength)s, %(aggression)s
                        )
                        ON DUPLICATE KEY UPDATE
                            pace = VALUES(pace),
                            acceleration = VALUES(acceleration),
                            sprint_speed = VALUES(sprint_speed),
                            shooting = VALUES(shooting),
                            passing = VALUES(passing),
                            dribbling = VALUES(dribbling),
                            defending = VALUES(defending),
                            physicality = VALUES(physicality)
                    """
                    cursor.execute(attr_query, attr_data)

                # Insert alternative positions
                if 'alt_positions' in player_data:
                    for position in player_data['alt_positions']:
                        alt_pos_query = """
                            INSERT IGNORE INTO player_alt_positions (player_id, position)
                            VALUES (%s, %s)
                        """
                        cursor.execute(alt_pos_query, (player_data['basic_info']['player_id'], position))

                # Insert playstyles
                if 'playstyles' in player_data:
                    for playstyle in player_data['playstyles']:
                        # First ensure playstyle exists
                        playstyle_query = """
                            INSERT INTO playstyles (name, description, is_plus)
                            VALUES (%(name)s, %(description)s, %(is_plus)s)
                            ON DUPLICATE KEY UPDATE
                                description = VALUES(description),
                                is_plus = VALUES(is_plus)
                        """
                        cursor.execute(playstyle_query, playstyle)

                        # Get playstyle ID
                        cursor.execute("SELECT id FROM playstyles WHERE name = %s", (playstyle['name'],))
                        playstyle_id = cursor.fetchone()[0]

                        # Link to player
                        player_playstyle_query = """
                            INSERT IGNORE INTO player_playstyles (player_id, playstyle_id)
                            VALUES (%s, %s)
                        """
                        cursor.execute(player_playstyle_query, (player_data['basic_info']['player_id'], playstyle_id))

                self.connection.commit()
                logger.info(f"Successfully inserted/updated player: {player_data['basic_info']['first_name']} {player_data['basic_info']['last_name']}")
                cursor.close()
                return True

            except Error as e:
                logger.error(f"Error inserting player data: {e}")
                self.connection.rollback()
                return False

    def log_scrape_attempt(self, player_id: int, player_url: str, status: str, error_message: Optional[str] = None):
        """
        Log a scraping attempt.

        Args:
            player_id: Player ID
            player_url: URL of player page
            status: Status of scrape ('success', 'error', 'pending')
            error_message: Optional error message
        """
        with self._lock:
            if not self.connection or not self.connection.is_connected():
                self.connect()

            try:
                cursor = self.connection.cursor()
                query = """
                    INSERT INTO scraping_log (player_id, player_url, status, error_message)
                    VALUES (%s, %s, %s, %s)
                """
                cursor.execute(query, (player_id, player_url, status, error_message))
                self.connection.commit()
                cursor.close()
            except Error as e:
                logger.error(f"Error logging scrape attempt: {e}")

    def save_discovered_urls(self, urls: List[str]) -> bool:
        """
        Save discovered player URLs to the database.

        Args:
            urls: List of player URLs

        Returns:
            bool: True if successful, False otherwise
        """
        if not self.connection or not self.connection.is_connected():
            self.connect()

        try:
            import re
            cursor = self.connection.cursor()
            query = """
                INSERT INTO player_urls (player_id, player_url)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE
                    discovered_at = discovered_at
            """

            # Extract player_id from each URL and prepare data
            data = []
            for url in urls:
                # Extract player_id from URL (e.g., .../mohamed-salah/209331)
                match = re.search(r'/(\d+)$', url)
                player_id = int(match.group(1)) if match else None
                data.append((player_id, url))

            # Execute batch insert
            cursor.executemany(query, data)
            self.connection.commit()
            cursor.close()
            logger.info(f"Saved {len(urls)} player URLs to database")
            return True
        except Error as e:
            logger.error(f"Error saving discovered URLs: {e}")
            return False

    def update_url_scraped(self, player_url: str) -> bool:
        """
        Update the last_scraped_at timestamp for a URL.

        Args:
            player_url: URL of the player page

        Returns:
            bool: True if successful, False otherwise
        """
        with self._lock:
            if not self.connection or not self.connection.is_connected():
                self.connect()

            try:
                cursor = self.connection.cursor()
                query = """
                    UPDATE player_urls
                    SET last_scraped_at = CURRENT_TIMESTAMP,
                        scrape_count = scrape_count + 1
                    WHERE player_url = %s
                """
                cursor.execute(query, (player_url,))
                self.connection.commit()
                cursor.close()
                return True
            except Error as e:
                logger.error(f"Error updating URL scraped timestamp: {e}")
                return False

    def get_urls_to_scrape(self, days_old: Optional[int] = None) -> List[str]:
        """
        Get player URLs that need to be scraped or re-scraped.

        Args:
            days_old: If specified, include URLs last scraped more than this many days ago.
                     If None, only return URLs that have never been scraped.

        Returns:
            List[str]: List of player URLs to scrape
        """
        if not self.connection or not self.connection.is_connected():
            self.connect()

        try:
            cursor = self.connection.cursor()

            if days_old is None:
                # Only get URLs that have never been scraped
                query = """
                    SELECT player_url
                    FROM player_urls
                    WHERE last_scraped_at IS NULL
                    ORDER BY discovered_at ASC
                """
                cursor.execute(query)
            else:
                # Get URLs that are either never scraped OR older than specified days
                query = """
                    SELECT player_url
                    FROM player_urls
                    WHERE last_scraped_at IS NULL
                       OR last_scraped_at < DATE_SUB(NOW(), INTERVAL %s DAY)
                    ORDER BY last_scraped_at ASC, discovered_at ASC
                """
                cursor.execute(query, (days_old,))

            results = cursor.fetchall()
            urls = [row[0] for row in results]
            cursor.close()

            logger.info(f"Found {len(urls)} URLs to scrape")
            return urls

        except Error as e:
            logger.error(f"Error getting URLs to scrape: {e}")
            return []
