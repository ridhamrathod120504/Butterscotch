"""Google Maps lead scraper using Playwright with headless Chromium.

Scrapes business leads from Google Maps search results, extracting contact
details, ratings, and business metadata for each result.

Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 12.6, 12.7, 12.8
"""

from __future__ import annotations

import asyncio
import logging
import re
import urllib.parse
from typing import Any

from app.scrapers.base_scraper import (
    BaseScraper,
    RawLead,
    ScraperConfig,
    SearchQuery,
    human_delay,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

GOOGLE_MAPS_BASE_URL = "https://www.google.com/maps/search/"

# How long to wait for the page / elements to load (Req 12.2)
PAGE_LOAD_TIMEOUT_MS: int = 30_000  # 30 s

# How long to pause when anti-bot detection is suspected (Req 11.6 / task spec)
ANTI_BOT_PAUSE_SECONDS: float = 60.0

# Maximum scroll attempts before giving up on lazy-loading more results (Req 12.3)
MAX_SCROLL_ATTEMPTS: int = 20

# Milliseconds to wait after each scroll for content to load
SCROLL_WAIT_MS: int = 1_500

# CSS selectors for the results feed and individual result cards
RESULTS_FEED_SELECTOR = 'div[role="feed"]'
RESULT_CARD_SELECTOR = 'div[role="feed"] > div > div > a'

# Selector for the "no results" notification
NO_RESULTS_SELECTOR = 'div[class*="section-no-result"]'

# Detail panel selectors
DETAIL_PANEL_NAME_SELECTOR = "h1.DUwDvf, h1[class*='DUwDvf']"
DETAIL_PANEL_CATEGORY_SELECTOR = "button.DkEaL, [class*='DkEaL']"
DETAIL_PANEL_ADDRESS_SELECTOR = 'button[data-item-id="address"]'
DETAIL_PANEL_PHONE_SELECTOR = 'button[data-item-id^="phone"]'
DETAIL_PANEL_WEBSITE_SELECTOR = 'a[data-item-id="authority"]'
DETAIL_PANEL_HOURS_SELECTOR = 'div[class*="t39EBf"]'
DETAIL_RATING_SELECTOR = 'div.F7nice span[aria-hidden="true"]'
DETAIL_REVIEW_COUNT_SELECTOR = 'div.F7nice span[aria-label*="review"]'

# Indicators of bot-detection / CAPTCHA
ANTI_BOT_SIGNALS: list[str] = [
    "unusual traffic",
    "captcha",
    "automated queries",
    "verify you're a human",
    "please verify",
]


# ---------------------------------------------------------------------------
# GoogleMapsScraper
# ---------------------------------------------------------------------------


class GoogleMapsScraper(BaseScraper):
    """Scrape business leads from Google Maps.

    Extends ``BaseScraper`` to inherit rate limiting, user-agent rotation,
    retry-with-backoff, and lead normalisation.  Uses async Playwright with
    headless Chromium for rendering the JavaScript-heavy Google Maps UI.

    Usage::

        scraper = GoogleMapsScraper()
        query = SearchQuery(keywords="restaurants", location="Mumbai", limit=50)
        leads = await scraper.search(query)
    """

    def __init__(self, config: ScraperConfig | None = None) -> None:
        default_config = ScraperConfig(
            source_name="google_maps",
            # Playwright manages its own HTTP stack; keep robots check on
            respect_robots=False,  # Maps JS app — robots.txt check not applicable
        )
        super().__init__(config or default_config)

    # ------------------------------------------------------------------
    # Public interface (required by BaseScraper)
    # ------------------------------------------------------------------

    async def search(self, query: SearchQuery) -> list[RawLead]:
        """Execute a Google Maps search and return normalised leads.

        Constructs a search URL from *query.keywords* and *query.location*
        (Req 12.1), loads the page with Playwright (Req 12.2), scrolls to
        trigger lazy loading (Req 12.3), extracts data from each card and
        its detail panel (Req 12.4–12.6), and returns up to *query.limit*
        leads (Req 12.7).  Returns an empty list when no results are found
        (Req 12.8).

        Parameters
        ----------
        query:
            Search parameters.  ``keywords`` should be a business category or
            industry; ``location`` should be a city or region string;
            ``limit`` caps the number of leads returned.

        Returns
        -------
        list[RawLead]
            Normalised lead records (may be empty).
        """
        search_url = self._build_search_url(query)
        self._logger.info(
            "Starting Google Maps scrape: query=%r location=%r limit=%d url=%s",
            query.keywords,
            query.location,
            query.limit,
            search_url,
            extra={
                "source": self.config.source_name,
                "query": query.keywords,
                "location": query.location,
                "limit": query.limit,
            },
        )

        try:
            leads = await self.retry_with_backoff(
                self._scrape,
                query,
                search_url,
                query=f"{query.keywords} {query.location}",
                url=search_url,
            )
            return leads or []
        except Exception as exc:  # noqa: BLE001
            self._logger.error(
                "Google Maps scrape failed permanently: %s",
                exc,
                extra={"source": self.config.source_name, "url": search_url},
            )
            return []

    # ------------------------------------------------------------------
    # Core scraping logic
    # ------------------------------------------------------------------

    async def _scrape(
        self,
        query: SearchQuery,
        search_url: str,
    ) -> list[RawLead]:
        """Open the browser, load the search page, and collect leads."""
        # Import here so the module loads even without Playwright installed
        from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-extensions",
                    "--disable-blink-features=AutomationControlled",
                ],
            )
            context = await browser.new_context(
                user_agent=self.user_agents.get(),
                viewport={"width": 1280, "height": 800},
                locale="en-US",
                timezone_id="America/New_York",
            )
            page = await context.new_page()

            # Mask navigator.webdriver to reduce bot-detection surface
            await page.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            )

            try:
                # --- Load search results page (Req 12.2) ---
                await page.goto(search_url, timeout=PAGE_LOAD_TIMEOUT_MS, wait_until="domcontentloaded")
                await human_delay()

                # Check for anti-bot / no-results early
                if await self._is_anti_bot_page(page):
                    self._logger.warning(
                        "Anti-bot detection on initial load — pausing %ss",
                        ANTI_BOT_PAUSE_SECONDS,
                        extra={"source": self.config.source_name, "url": search_url},
                    )
                    await asyncio.sleep(ANTI_BOT_PAUSE_SECONDS)
                    raise RuntimeError("Anti-bot detection triggered")

                if await self._has_no_results(page):
                    self._logger.info(
                        "Google Maps returned no results for %r in %r",
                        query.keywords,
                        query.location,
                        extra={"source": self.config.source_name},
                    )
                    return []  # Req 12.8

                # Wait for the results feed to appear
                try:
                    await page.wait_for_selector(RESULTS_FEED_SELECTOR, timeout=PAGE_LOAD_TIMEOUT_MS)
                except PlaywrightTimeout:
                    self._logger.warning(
                        "Results feed selector not found — may be no results",
                        extra={"source": self.config.source_name},
                    )
                    return []

                # --- Scroll to load more results (Req 12.3) ---
                await self._scroll_results(page, target_count=query.limit)

                # --- Collect card links ---
                card_links = await page.query_selector_all(RESULT_CARD_SELECTOR)
                self._logger.info(
                    "Found %d result cards (target=%d)",
                    len(card_links),
                    query.limit,
                    extra={"source": self.config.source_name},
                )

                leads: list[RawLead] = []

                for idx, card in enumerate(card_links):
                    if len(leads) >= query.limit:
                        break

                    await self.rate_limiter.acquire()

                    try:
                        lead = await self._extract_lead_from_card(page, card, search_url)
                        if lead:
                            leads.append(lead)
                    except PlaywrightTimeout:
                        self._logger.debug(
                            "Timeout extracting card %d — skipping",
                            idx,
                            extra={"source": self.config.source_name},
                        )
                    except Exception as exc:  # noqa: BLE001
                        self._logger.debug(
                            "Error extracting card %d: %s — skipping",
                            idx,
                            exc,
                            extra={"source": self.config.source_name},
                        )

                    # Human-like delay between card interactions (Req 11.6)
                    await human_delay()

                    # Spot-check for anti-bot after every 10 leads
                    if idx > 0 and idx % 10 == 0:
                        if await self._is_anti_bot_page(page):
                            self._logger.warning(
                                "Anti-bot detection mid-scrape after %d cards — pausing",
                                idx,
                                extra={"source": self.config.source_name},
                            )
                            await asyncio.sleep(ANTI_BOT_PAUSE_SECONDS)
                            break

                self._logger.info(
                    "Google Maps scrape complete: %d leads collected",
                    len(leads),
                    extra={"source": self.config.source_name},
                )
                return leads

            finally:
                await context.close()
                await browser.close()

    # ------------------------------------------------------------------
    # Scrolling (Req 12.3)
    # ------------------------------------------------------------------

    async def _scroll_results(self, page: Any, *, target_count: int) -> None:
        """Scroll the results feed to trigger lazy loading.

        Scrolls until at least *target_count* cards are visible or no new
        cards appear after MAX_SCROLL_ATTEMPTS consecutive scrolls.
        """
        feed = await page.query_selector(RESULTS_FEED_SELECTOR)
        if not feed:
            return

        last_count = 0
        stale_scrolls = 0
        max_stale = 3  # stop if 3 consecutive scrolls yield no new cards

        for attempt in range(MAX_SCROLL_ATTEMPTS):
            cards = await page.query_selector_all(RESULT_CARD_SELECTOR)
            current_count = len(cards)

            if current_count >= target_count:
                self._logger.debug(
                    "Scroll: reached %d cards (target=%d) after %d scrolls",
                    current_count,
                    target_count,
                    attempt,
                )
                break

            # Scroll the feed element to its bottom
            await feed.evaluate("el => el.scrollTo(0, el.scrollHeight)")
            await asyncio.sleep(SCROLL_WAIT_MS / 1000)

            if current_count == last_count:
                stale_scrolls += 1
                if stale_scrolls >= max_stale:
                    self._logger.debug(
                        "Scroll: no new cards after %d consecutive scrolls — stopping",
                        stale_scrolls,
                    )
                    break
            else:
                stale_scrolls = 0

            last_count = current_count

    # ------------------------------------------------------------------
    # Card extraction (Req 12.4, 12.5, 12.6)
    # ------------------------------------------------------------------

    async def _extract_lead_from_card(
        self,
        page: Any,
        card: Any,
        search_url: str,
    ) -> RawLead | None:
        """Click a result card and extract all available lead data.

        Attempts to extract listing-level data first (Req 12.4), then clicks
        the card to open the detail panel for richer data (Req 12.5, 12.6).
        Returns ``None`` if no company name can be determined.
        """
        from playwright.async_api import TimeoutError as PlaywrightTimeout

        # --- Quick data from the card aria-label (often "Name · Category · Address") ---
        card_label = await card.get_attribute("aria-label") or ""
        card_href = await card.get_attribute("href") or ""

        # Click to open the detail panel (Req 12.5)
        try:
            await card.click()
            await page.wait_for_load_state("networkidle", timeout=PAGE_LOAD_TIMEOUT_MS)
        except PlaywrightTimeout:
            # Fallback: load state timed out but panel may still be usable
            await asyncio.sleep(1.5)
        except Exception:
            await asyncio.sleep(1.5)

        await human_delay(0.5, 1.5)

        # --- Extract from detail panel (Req 12.4, 12.6) ---
        raw = await self._extract_detail_panel(page, card_label, card_href)

        if not raw.get("company_name"):
            return None

        raw["source"] = "google_maps"
        raw["source_url"] = search_url

        return self.normalize_lead(raw)

    async def _extract_detail_panel(
        self,
        page: Any,
        fallback_label: str,
        card_href: str,
    ) -> dict[str, Any]:
        """Extract all data fields from the currently open detail panel.

        Returns a dict with keys matching ``RawLead`` field names plus
        any extra fields (business_hours, category) that go into extra_data.
        """
        raw: dict[str, Any] = {}

        # Company name (Req 12.4)
        name = await self._get_text(page, DETAIL_PANEL_NAME_SELECTOR)
        if not name and fallback_label:
            # aria-label is usually "Business Name" or "Business Name · Category"
            name = fallback_label.split("·")[0].strip()
        raw["company_name"] = name or ""

        # Category (Req 12.6)
        category = await self._get_text(page, DETAIL_PANEL_CATEGORY_SELECTOR)
        if category:
            raw["category"] = category
            raw["industry"] = category  # map to RawLead.industry

        # Address (Req 12.4)
        address = await self._get_attribute(page, DETAIL_PANEL_ADDRESS_SELECTOR, "aria-label")
        if address:
            # aria-label often: "Address: 123 Main St, City"
            address = re.sub(r"^Address:\s*", "", address, flags=re.IGNORECASE).strip()
        if not address:
            address = await self._get_text(page, DETAIL_PANEL_ADDRESS_SELECTOR)
        raw["address"] = address or None

        # Phone (Req 12.4)
        phone = await self._get_attribute(page, DETAIL_PANEL_PHONE_SELECTOR, "aria-label")
        if phone:
            phone = re.sub(r"^Phone:\s*", "", phone, flags=re.IGNORECASE).strip()
        if not phone:
            phone = await self._get_text(page, DETAIL_PANEL_PHONE_SELECTOR)
        raw["phone"] = _clean_phone(phone)

        # Website (Req 12.4)
        website_href = await self._get_attribute(page, DETAIL_PANEL_WEBSITE_SELECTOR, "href")
        raw["website"] = website_href or None

        # Rating (Req 12.4)
        rating_text = await self._get_text(page, DETAIL_RATING_SELECTOR)
        raw["rating"] = _parse_float(rating_text)

        # Review count (Req 12.6)
        review_label = await self._get_attribute(
            page, DETAIL_REVIEW_COUNT_SELECTOR, "aria-label"
        )
        if not review_label:
            review_label = await self._get_text(page, DETAIL_REVIEW_COUNT_SELECTOR)
        raw["review_count"] = _parse_review_count(review_label)

        # Business hours (Req 12.6)
        hours = await self._get_text(page, DETAIL_PANEL_HOURS_SELECTOR)
        if hours:
            raw["business_hours"] = hours.strip()

        return raw

    # ------------------------------------------------------------------
    # Page / element helpers
    # ------------------------------------------------------------------

    async def _get_text(self, page: Any, selector: str) -> str:
        """Return inner text of the first matching element, or empty string."""
        try:
            el = await page.query_selector(selector)
            if el:
                return (await el.inner_text()).strip()
        except Exception:
            pass
        return ""

    async def _get_attribute(self, page: Any, selector: str, attr: str) -> str:
        """Return an attribute value from the first matching element, or ''."""
        try:
            el = await page.query_selector(selector)
            if el:
                value = await el.get_attribute(attr)
                return (value or "").strip()
        except Exception:
            pass
        return ""

    async def _is_anti_bot_page(self, page: Any) -> bool:
        """Return True if the page content looks like a CAPTCHA / block page."""
        try:
            content = (await page.content()).lower()
            return any(signal in content for signal in ANTI_BOT_SIGNALS)
        except Exception:
            return False

    async def _has_no_results(self, page: Any) -> bool:
        """Return True when Google Maps reports no results for the search."""
        try:
            content = (await page.content()).lower()
            # Look for the standard "no results" phrases Google Maps uses
            no_results_phrases = [
                "no results found",
                "google maps can't find",
                "didn't match any places",
            ]
            if any(phrase in content for phrase in no_results_phrases):
                return True
            # Also check for the dedicated no-result element
            el = await page.query_selector(NO_RESULTS_SELECTOR)
            return el is not None
        except Exception:
            return False

    # ------------------------------------------------------------------
    # URL construction (Req 12.1)
    # ------------------------------------------------------------------

    @staticmethod
    def _build_search_url(query: SearchQuery) -> str:
        """Construct a Google Maps search URL from query keywords and location.

        Combines *keywords* and *location* into a single search term so that
        Google Maps returns geographically relevant results (Req 12.1).

        Examples
        --------
        >>> GoogleMapsScraper._build_search_url(
        ...     SearchQuery(keywords="restaurants", location="Mumbai")
        ... )
        'https://www.google.com/maps/search/restaurants+in+Mumbai'
        """
        keywords = query.keywords.strip()
        location = query.location.strip()

        if location:
            search_term = f"{keywords} in {location}"
        else:
            search_term = keywords

        encoded = urllib.parse.quote_plus(search_term)
        return f"{GOOGLE_MAPS_BASE_URL}{encoded}"


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------


def _parse_float(text: str | None) -> float | None:
    """Extract a float rating from a string like '4.5' or '4.5 stars'."""
    if not text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            pass
    return None


def _parse_review_count(text: str | None) -> int | None:
    """Extract an integer review count from strings like '(1,234 reviews)'."""
    if not text:
        return None
    # Remove commas from numbers then find the first integer
    cleaned = text.replace(",", "")
    match = re.search(r"(\d+)", cleaned)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            pass
    return None


def _clean_phone(text: str | None) -> str | None:
    """Strip common junk from a phone string; return None if empty."""
    if not text:
        return None
    # Remove known prefix labels
    cleaned = re.sub(r"^(Phone|Tel|Mobile|Fax):\s*", "", text, flags=re.IGNORECASE)
    cleaned = cleaned.strip()
    return cleaned or None
