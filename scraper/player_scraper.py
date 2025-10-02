"""Player data scraper for EA Sports FC 26."""

import re
import logging
import asyncio
import random
from typing import Dict, List, Optional
from playwright.async_api import async_playwright, Page, Browser, Playwright

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PlayerScraper:
    """Scrapes player data from EA Sports FC 26 ratings website."""

    def __init__(self, base_url: str, delay: float = 3.0, min_delay: float = 2.0,
                 max_delay: float = 5.0, male_only: bool = True, womens_leagues: List[str] = None,
                 proxy: Optional[str] = None, scraper_id: int = 0):
        """
        Initialize the player scraper.

        Args:
            base_url: Base URL of the ratings website
            delay: Base delay between requests in seconds
            min_delay: Minimum random delay between requests
            max_delay: Maximum random delay between requests
            male_only: If True, filter out female players
            womens_leagues: List of women's league names to filter out
            proxy: Optional proxy server URL (e.g., 'http://proxy.example.com:8080')
            scraper_id: Unique identifier for this scraper instance
        """
        self.base_url = base_url
        self.delay = delay
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.male_only = male_only
        self.womens_leagues = womens_leagues or []
        self.proxy = proxy
        self.scraper_id = scraper_id
        self.is_blocked = False  # Track if this scraper's proxy is blocked
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None

    async def start(self):
        """Start the browser session."""
        try:
            self.playwright = await async_playwright().start()
            logger.info("Playwright started")

            # Prepare browser launch options
            launch_options = {
                'headless': False,
                'args': [
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage'
                ]
            }

            # Add proxy to browser launch if configured
            if self.proxy:
                proxy_config = self._parse_proxy_url(self.proxy)
                launch_options['proxy'] = proxy_config
                logger.info(f"Configuring browser with proxy: {proxy_config['server']}")
                if 'username' in proxy_config:
                    logger.info(f"Using proxy authentication for user: {proxy_config['username']}")

            # Use Playwright's Chromium (visible browser - EA blocks headless)
            self.browser = await self.playwright.chromium.launch(**launch_options)
            logger.info("Browser launched successfully")

            # Prepare page options
            page_options = {
                'viewport': {'width': 1920, 'height': 1080},
                'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
            }

            # Create page with realistic viewport and current Chrome user agent
            self.page = await self.browser.new_page(**page_options)
            logger.info("Browser page created")

            # Set longer default timeout for dynamic content
            self.page.set_default_timeout(60000)

            # Set extra headers
            await self.page.set_extra_http_headers({
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
            })

            logger.info("Browser session started successfully")

        except Exception as e:
            logger.error(f"Error starting browser session: {e}", exc_info=True)
            # Keep browser open for debugging
            if self.browser:
                logger.error("Browser will remain open for debugging. Press Ctrl+C to exit.")
                await asyncio.sleep(30)  # Keep open for 30 seconds
            raise

    async def stop(self):
        """Stop the browser session."""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
            logger.info("Browser session closed")

    async def extract_player_data(self, player_url: str) -> Optional[Dict]:
        """
        Extract all data from a player page.

        Args:
            player_url: Full URL to the player page

        Returns:
            Dictionary containing all player data or None if extraction fails
        """
        if not self.page:
            await self.start()

        try:
            logger.info(f"Scraping: {player_url}")
            logger.debug(f"Navigating to {player_url}...")
            await self.page.goto(player_url, wait_until='domcontentloaded', timeout=60000)
            logger.debug(f"Successfully loaded page")

            # Check for access denied / blocked page
            if await self._check_access_denied():
                logger.error("=" * 80)
                logger.error(f"🚫 ACCESS DENIED DETECTED - SCRAPER {self.scraper_id} 🚫")
                logger.error(f"URL: {player_url}")
                logger.error(f"Proxy: {self.proxy}")
                logger.error(f"The site is blocking your requests. Possible causes:")
                logger.error(f"  - Proxy IP is banned/blocked")
                logger.error(f"  - Rate limit exceeded")
                logger.error(f"  - CAPTCHA or security challenge")
                logger.error(f"")
                logger.error(f"⚠️  Shutting down Scraper {self.scraper_id} - proxy port is burned")
                logger.error(f"✅ Other scrapers will continue working")
                logger.error("=" * 80)

                # Mark this scraper as blocked
                self.is_blocked = True

                # Shut down this scraper's browser
                await self.stop()

                # Raise exception to stop this scraper
                raise Exception(f"ACCESS DENIED - Scraper {self.scraper_id} blocked and shut down")

            # Wait for main content to load
            await self.page.wait_for_selector('h1', timeout=10000)
            # Additional wait for dynamic content
            await asyncio.sleep(2)

            # Extract player ID from URL
            player_id_match = re.search(r'/(\d+)$', player_url)
            if not player_id_match:
                logger.error(f"Could not extract player ID from URL: {player_url}")
                return None

            player_id = int(player_id_match.group(1))

            # Capture and save player card image
            card_image_path = await self._save_player_card(player_id)

            # Extract basic information
            basic_info = await self._extract_basic_info(player_id)
            if basic_info:
                basic_info['card_image_path'] = card_image_path
            if not basic_info:
                return None

            # Extract attributes
            attributes = await self._extract_attributes()

            # Extract alternative positions
            alt_positions = await self._extract_alt_positions()

            # Extract playstyles
            playstyles = await self._extract_playstyles()

            player_data = {
                'basic_info': basic_info,
                'attributes': attributes,
                'alt_positions': alt_positions,
                'playstyles': playstyles
            }

            # Check if player should be filtered out
            if self.male_only and self._is_female_player(basic_info.get('league')):
                logger.info(f"Skipping female player: {basic_info.get('first_name')} {basic_info.get('last_name')} ({basic_info.get('league')})")
                return None

            # Add random delay between requests to avoid overloading the server
            delay_time = random.uniform(self.min_delay, self.max_delay)
            logger.debug(f"Waiting {delay_time:.2f} seconds before next request...")
            await asyncio.sleep(delay_time)

            return player_data

        except Exception as e:
            logger.error(f"Error extracting data from {player_url}: {e}")
            return None

    async def _check_access_denied(self) -> bool:
        """
        Check if the page shows an access denied or blocked message.

        Returns:
            True if access is denied/blocked, False otherwise
        """
        try:
            # Get page content
            page_content = await self.page.content()
            page_title = await self.page.title()

            # Check for common access denied patterns
            denied_patterns = [
                'access denied',
                'access forbidden',
                '403 forbidden',
                'blocked',
                'you don\'t have permission',
                'you do not have permission',
                'this site can\'t be reached',
                'captcha',
                'verify you are human',
                'security check',
                'unusual traffic',
                'automated requests',
                'robot',
                'too many requests',
                'rate limit'
            ]

            page_content_lower = page_content.lower()
            page_title_lower = page_title.lower()

            for pattern in denied_patterns:
                if pattern in page_content_lower or pattern in page_title_lower:
                    logger.warning(f"Detected block pattern: '{pattern}'")
                    logger.warning(f"Page title: {page_title}")

                    # Take a screenshot for debugging
                    try:
                        import os
                        os.makedirs('blocked_screenshots', exist_ok=True)
                        screenshot_path = f"blocked_screenshots/blocked_{int(asyncio.get_event_loop().time())}.png"
                        await self.page.screenshot(path=screenshot_path)
                        logger.warning(f"Screenshot saved to: {screenshot_path}")
                    except Exception as screenshot_error:
                        logger.debug(f"Could not save screenshot: {screenshot_error}")

                    return True

            # Check if page is suspiciously small (likely an error page)
            if len(page_content) < 500:
                logger.warning(f"Page content suspiciously small ({len(page_content)} bytes)")
                logger.debug(f"Page content: {page_content[:200]}")
                return True

            return False

        except Exception as e:
            logger.warning(f"Error checking for access denied: {e}")
            return False

    def _parse_proxy_url(self, proxy_url: str) -> Dict:
        """
        Parse proxy URL and extract server, username, and password.

        Args:
            proxy_url: Proxy URL in format http://user:pass@host:port or http://host:port

        Returns:
            Dict with 'server' and optionally 'username' and 'password'
        """
        from urllib.parse import urlparse

        parsed = urlparse(proxy_url)

        proxy_config = {}

        # Extract scheme and netloc
        if parsed.username and parsed.password:
            # Has authentication
            proxy_config['server'] = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
            proxy_config['username'] = parsed.username
            proxy_config['password'] = parsed.password
        else:
            # No authentication
            proxy_config['server'] = proxy_url

        return proxy_config

    def _is_female_player(self, league: Optional[str]) -> bool:
        """
        Check if a player is female based on their league.

        Args:
            league: Player's league name

        Returns:
            True if player is female, False otherwise
        """
        if not league:
            return False

        # Check if league is in the women's leagues list
        for womens_league in self.womens_leagues:
            if womens_league.lower() in league.lower():
                return True

        return False

    async def _extract_basic_info(self, player_id: int) -> Optional[Dict]:
        """Extract basic player information."""
        try:
            # Get player name from heading
            heading = await self.page.locator('h1').first.text_content()
            # Remove " EA SPORTS FC™ 26 Player Ratings" suffix
            name = heading.replace(" EA SPORTS FC™ 26 Player Ratings", "").strip()
            name_parts = name.split(' ', 1)
            first_name = name_parts[0] if len(name_parts) > 0 else ''
            last_name = name_parts[1] if len(name_parts) > 1 else ''

            # Get overall rating from the text content
            rating_text = await self.page.get_by_text(re.compile(r"overall rating.*is \d+")).text_content()
            overall_rating = int(re.search(r'is (\d+)', rating_text).group(1))

            # Extract position
            position = await self._get_stat_value("Position")

            # Extract physical stats
            age_text = await self._get_stat_value("Age")
            age = int(age_text) if age_text else None

            nationality = await self._get_stat_value("Nation")
            league = await self._get_stat_value("League")
            club = await self._get_stat_value("Team")

            # Extract height
            height_display = await self._get_stat_value("Height")
            height_cm = None
            if height_display:
                height_match = re.search(r'(\d+)cm', height_display)
                if height_match:
                    height_cm = int(height_match.group(1))

            # Extract weight
            weight_display = await self._get_stat_value("Weight")
            weight_kg = None
            if weight_display:
                weight_match = re.search(r'(\d+)kg', weight_display)
                if weight_match:
                    weight_kg = int(weight_match.group(1))

            # Extract preferred foot
            preferred_foot = await self._get_stat_value("Preferred Foot")

            # Extract weak foot (from aria-label "3/5" format)
            weak_foot = None
            try:
                weak_foot_section = self.page.locator('text="Weak Foot"').locator('..')
                # Find element with aria-label containing rating (e.g., "3/5")
                aria_label_elem = weak_foot_section.locator('[aria-label*="/"]').first
                aria_label = await aria_label_elem.get_attribute('aria-label', timeout=5000)
                if aria_label and '/' in aria_label:
                    weak_foot = int(aria_label.split('/')[0])
                    logger.info(f"Extracted weak foot: {weak_foot} stars")
            except Exception as e:
                logger.warning(f"Could not extract weak foot: {e}")

            # Extract skill moves (from aria-label "4/5" format)
            skill_moves = None
            try:
                skill_moves_section = self.page.locator('text="Skill Moves"').locator('..')
                # Find element with aria-label containing rating (e.g., "4/5")
                aria_label_elem = skill_moves_section.locator('[aria-label*="/"]').first
                aria_label = await aria_label_elem.get_attribute('aria-label', timeout=5000)
                if aria_label and '/' in aria_label:
                    skill_moves = int(aria_label.split('/')[0])
                    logger.info(f"Extracted skill moves: {skill_moves} stars")
            except Exception as e:
                logger.warning(f"Could not extract skill moves: {e}")

            return {
                'player_id': player_id,
                'first_name': first_name,
                'last_name': last_name,
                'overall_rating': overall_rating,
                'position': position,
                'age': age,
                'nationality': nationality,
                'league': league,
                'club': club,
                'height_cm': height_cm,
                'height_display': height_display,
                'weight_kg': weight_kg,
                'weight_display': weight_display,
                'preferred_foot': preferred_foot,
                'weak_foot': weak_foot,
                'skill_moves': skill_moves
            }

        except Exception as e:
            logger.error(f"Error extracting basic info: {e}")
            return None

    async def _extract_attributes(self) -> Dict[str, Optional[int]]:
        """Extract all player attributes."""
        attributes = {}

        # Define attribute mappings (category -> [sub-attributes])
        attribute_map = {
            'Pace': ['Acceleration', 'Sprint Speed'],
            'Shooting': ['Positioning', 'Finishing', 'Shot Power', 'Long Shots', 'Volleys', 'Penalties'],
            'Passing': ['Vision', 'Crossing', 'Free Kick Accuracy', 'Short Passing', 'Long Passing', 'Curve'],
            'Dribbling': ['Agility', 'Balance', 'Reactions', 'Ball Control', 'Dribbling', 'Composure'],
            'Defending': ['Interceptions', 'Heading Accuracy', 'Def Awareness', 'Standing Tackle', 'Sliding Tackle'],
            'Physicality': ['Jumping', 'Stamina', 'Strength', 'Aggression']
        }

        try:
            # Extract main category values
            for category in attribute_map.keys():
                value = await self._get_attribute_value(category)
                attributes[category.lower()] = value

            # Extract sub-attributes
            for category, sub_attrs in attribute_map.items():
                for sub_attr in sub_attrs:
                    value = await self._get_attribute_value(sub_attr)
                    # Convert to snake_case for database column names
                    key = sub_attr.lower().replace(' ', '_')
                    # Handle special case for "Dribbling" sub-attribute
                    if key == 'dribbling' and 'dribbling' in attributes:
                        key = 'dribbling_skill'
                    attributes[key] = value

            return attributes

        except Exception as e:
            logger.error(f"Error extracting attributes: {e}")
            return {}

    async def _extract_alt_positions(self) -> List[str]:
        """Extract alternative positions."""
        try:
            alt_positions = []
            # Look for "Alt Positions" section
            alt_pos_section = self.page.locator('text="Alt Positions"').locator('..').locator('..')
            if await alt_pos_section.count() > 0:
                # Find all position elements within the section
                positions = await alt_pos_section.locator('text=/^[A-Z]{2,3}$/').all_text_contents()
                alt_positions = [pos.strip() for pos in positions if pos.strip()]

            return alt_positions

        except Exception as e:
            logger.error(f"Error extracting alternative positions: {e}")
            return []

    async def _extract_playstyles(self) -> List[Dict]:
        """Extract player playstyles."""
        playstyles = []

        try:
            # Find all playstyle links
            playstyle_elements = await self.page.locator('a[href*="/ratings/abilities-ratings/"]').all()

            for element in playstyle_elements:
                try:
                    # Get playstyle name from heading
                    heading = element.locator('h5').first
                    name = (await heading.text_content()).strip()

                    # Get description from paragraph
                    description_elem = element.locator('p').first
                    description = (await description_elem.text_content()).strip() if await description_elem.count() > 0 else ''

                    # Check if it's a PlayStyle+ (has "+" in name)
                    is_plus = '+' in name

                    playstyles.append({
                        'name': name,
                        'description': description,
                        'is_plus': is_plus
                    })

                except Exception as e:
                    logger.warning(f"Error extracting playstyle: {e}")
                    continue

            return playstyles

        except Exception as e:
            logger.error(f"Error extracting playstyles: {e}")
            return []

    async def _save_player_card(self, player_id: int) -> Optional[str]:
        """
        Capture and save the player card image.

        Args:
            player_id: Player's ID

        Returns:
            Relative path to saved card image or None if capture fails
        """
        try:
            import os

            # Create cards directory if it doesn't exist
            cards_dir = 'cards'
            os.makedirs(cards_dir, exist_ok=True)

            # Find the player card element (usually an img or a canvas with the card design)
            # The card is typically in a specific container - let's try to find it
            card_filename = f"{player_id}.png"
            card_path = os.path.join(cards_dir, card_filename)

            # Try to find and screenshot the player card image
            # The card might be in different elements depending on the page structure
            try:
                # Look for the player card - try multiple selectors in order of preference
                # 1. Try finding img with common card-related attributes
                card_element = self.page.locator('img[src*="rating"], img[alt*="rating"], canvas').first
                if await card_element.count() > 0:
                    await card_element.screenshot(path=card_path)
                    logger.info(f"Player card saved to {card_path}")
                    return card_path

                # 2. Fallback: Look for any prominent img element on the page
                card_element = self.page.locator('img').first
                if await card_element.count() > 0:
                    await card_element.screenshot(path=card_path)
                    logger.info(f"Player card saved to {card_path} (fallback method)")
                    return card_path

            except Exception as e:
                logger.warning(f"Error capturing card element: {e}")
                # Final fallback: screenshot a specific section where card appears
                logger.info(f"Attempting final fallback card capture for player {player_id}")
                await self.page.locator('h1').first.screenshot(path=card_path)
                return card_path

        except Exception as e:
            logger.warning(f"Could not save player card: {e}")
            return None

    async def _get_stat_value(self, stat_name: str) -> Optional[str]:
        """
        Get a stat value by its label.

        Args:
            stat_name: Name of the stat (e.g., "Position", "Age")

        Returns:
            Stat value as string or None
        """
        try:
            # Find the label element - it should be within a container with the value
            label_elem = self.page.locator(f'text="{stat_name}"').first
            # Get the immediate parent (the stat item div)
            parent = label_elem.locator('..')

            # Get parent's text and strip out the label
            parent_text = (await parent.text_content()).strip()

            # Extract just the first line/value after the label
            if parent_text.startswith(stat_name):
                # Remove label and get the value
                value = parent_text[len(stat_name):].strip()

                # Split by common delimiters to get just the first value
                # (since the parent might contain multiple stats)
                for delimiter in ['\n', 'Nation', 'League', 'Team', 'Weak', 'Skill', 'Preferred', 'Height', 'Weight', 'Alt']:
                    if delimiter in value and delimiter != stat_name:
                        value = value.split(delimiter)[0].strip()
                        break

                logger.debug(f"{stat_name}: '{value}'")
                return value if value else None

            return None
        except Exception as e:
            logger.debug(f"Could not extract {stat_name}: {e}")
            return None

    async def _get_attribute_value(self, attr_name: str) -> Optional[int]:
        """
        Get an attribute value by its name.

        Args:
            attr_name: Name of the attribute (e.g., "Pace", "Shooting")

        Returns:
            Attribute value as integer or None
        """
        try:
            # Find the attribute by text and get its sibling value
            attr_elem = self.page.get_by_text(attr_name, exact=True).first
            parent = attr_elem.locator('..')
            # The value is typically in a sibling element
            value_text = await parent.locator('text=/^\\d+$/').first.text_content()
            return int(value_text) if value_text else None
        except:
            return None

    def get_all_player_urls(self, db_manager=None) -> List[str]:
        """
        Get all player URLs from the ratings homepage with pagination.

        Args:
            db_manager: Optional DatabaseManager to save URLs incrementally

        Returns:
            List of player page URLs
        """
        if not self.page:
            self.start()

        try:
            logger.info(f"Loading ratings homepage: {self.base_url}")
            self.page.goto(self.base_url, wait_until='domcontentloaded', timeout=60000)

            # Wait for player links to load
            time.sleep(3)

            player_urls = set()
            page_num = 1

            while True:
                logger.info(f"Scraping page {page_num}...")

                # Find all player links on current page
                player_links = self.page.locator('a[href*="/ratings/player-ratings/"]').all()

                page_urls_list = []
                for link in player_links:
                    href = link.get_attribute('href')
                    if href and '/ratings/player-ratings/' in href:
                        # Construct full URL if needed
                        if href.startswith('/'):
                            full_url = f"https://www.ea.com{href}"
                        else:
                            full_url = href
                        if full_url not in player_urls:
                            player_urls.add(full_url)
                            page_urls_list.append(full_url)

                logger.info(f"Found {len(page_urls_list)} new player URLs on page {page_num} (total: {len(player_urls)})")

                # Save URLs from this page to database immediately
                if db_manager and page_urls_list:
                    db_manager.save_discovered_urls(page_urls_list)

                # Look for next page link (e.g., href="?gender=0&page=2")
                next_page_num = page_num + 1
                next_link = None

                try:
                    # Look for link with next page number in href
                    next_link = self.page.locator(f'a[href*="page={next_page_num}"]').first

                    # Alternative: look for arrow button with aria-label matching next page
                    if next_link.count() == 0:
                        next_link = self.page.locator(f'a[aria-label="{next_page_num}"]').first

                    # Alternative: look for pagination arrow
                    if next_link.count() == 0:
                        next_link = self.page.locator('a.Pagination_arrow__TZTVq').last
                except:
                    pass

                # If we found a next link, click it
                if next_link and next_link.count() > 0:
                    try:
                        next_link.click()
                        time.sleep(3)  # Wait for next page to load
                        page_num += 1
                    except Exception as e:
                        logger.info(f"No more pages to load: {e}")
                        break
                else:
                    logger.info("No next page found, finished pagination")
                    break

            logger.info(f"Found {len(player_urls)} unique player URLs across {page_num} pages")
            return list(player_urls)

        except Exception as e:
            logger.error(f"Error getting player URLs: {e}")
            return []
