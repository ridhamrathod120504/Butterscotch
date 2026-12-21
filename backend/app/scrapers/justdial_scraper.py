"""JustDial lead scraper using BeautifulSoup4 for HTML parsing.

Scrapes business leads from JustDial search results, extracting company
names, phone numbers, addresses, and ratings for each listed business.

Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6
"""

from __future__ import annotations

import asyncio
import logging
import re
import urllib.parse
from typing import Any

from bs4 import BeautifulSoup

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

JUSTDIAL_BASE_URL = "https://www.justdial.com"

# Max pages to scrape per search (Req 13.4)
MAX_PAGES: int = 10

# Mandatory inter-page delay in seconds (Req 13.5)
PAGE_DELAY_SECONDS: float = 3.0

# CAPTCHA / block page detection phrases (Req 13.6)
CAPTCHA_SIGNALS: list[str] = [
    "captcha",
    "are you a robot",
    "verify you are human",
    "access denied",
    "blocked",
    "unusual traffic",
    "please verify",
    "security check",
]

# CSS class fragments used by JustDial result cards
# JustDial frequently updates its HTML structure, so we use broad, durable
# selectors and fall back gracefully when elements are missing.

# Result list container selectors (try in order)
RESULT_LIST_SELECTORS: list[str] = [
    "ul.search-results-list",
    "section.search-results",
    "ul.list",
    "div.resultbox_info",
    '[class*="resultbox"]',
    "ul#mainContent",
    "div.jd-listing",
]

# Individual result card selectors within the list container
RESULT_CARD_SELECTORS: list[str] = [
    "li.resultbox",
    "li[class*='result']",
    "div[class*='resultbox']",
    "li.cntanr",
    "div.jd-listing-item",
]

# Field-level selectors within a card
COMPANY_NAME_SELECTORS: list[str] = [
    "span.lng_cont_name",
    "h2.jd-heading-medium-11-msonick",
    "a.jd-name",
    "span[class*='fn']",
    "h2[class*='companyname']",
    "span.companyname",
    "[class*='companyname']",
    "[class*='company-name']",
    "a.resultbox_title_anchor",
    "h2",
]

PHONE_SELECTORS: list[str] = [
    "p.contact-info span.tel",
    "a[href^='tel:']",
    "span.mobilesv",
    "span[class*='contact']",
    "p.jd-phone",
    "[class*='phone']",
    "[class*='contact']",
    "span.callnow_cont",
]

ADDRESS_SELECTORS: list[str] = [
    "span.cont_fl_addr",
    "p.jd-address",
    "span[class*='address']",
    "span.address",
    "[class*='addr']",
    "p.address",
]

RATING_SELECTORS: list[str] = [
    "span.jd_rating",
    "span[class*='rating']",
    "[class*='star-rating']",
    "div.jd-rating span",
    "span.rt_count",
    "div[class*='rating']",
]


# ---------------------------------------------------------------------------
# JustDialScraper
# ---------------------------------------------------------------------------


class JustDialScraper(BaseScraper):
    """Scrape business leads from JustDial.

    Extends ``BaseScraper`` to inherit rate limiting, user-agent rotation,
    retry-with-backoff, and lead normalisation.  Uses ``httpx`` (via
    ``BaseScraper.fetch_html``) and ``BeautifulSoup4`` for HTML parsing since
    JustDial serves server-rendered HTML (Req 13.2).

    Usage::

        scraper = JustDialScraper()
        query = SearchQuery(keywords="restaurants", location="Mumbai", limit=50)
        leads = await scraper.search(query)
    """

    def __init__(self, config: ScraperConfig | None = None) -> None:
        default_config = ScraperConfig(
            source_name="justdial",
            # JustDial's robots.txt may block scrapers; we respect it
            respect_robots=True,
        )
        super().__init__(config or default_config)

    # ------------------------------------------------------------------
    # Public interface (required by BaseScraper)
    # ------------------------------------------------------------------

    async def search(self, query: SearchQuery) -> list[RawLead]:
        """Execute a JustDial search and return normalised leads.

        Constructs a search URL from *query.keywords* and *query.location*
        (Req 13.1), fetches HTML using BeautifulSoup4 (Req 13.2), extracts
        company_name, phone, address, and rating from result cards (Req 13.3),
        navigates up to 10 pages (Req 13.4), enforces 3-second inter-page
        delays (Req 13.5), and returns collected leads on CAPTCHA detection
        (Req 13.6).

        Parameters
        ----------
        query:
            Search parameters.  ``keywords`` should be a business category;
            ``location`` should be a city name; ``limit`` caps returned leads.

        Returns
        -------
        list[RawLead]
            Normalised lead records (may be empty).
        """
        self._logger.info(
            "Starting JustDial scrape: query=%r location=%r limit=%d",
            query.keywords,
            query.location,
            query.limit,
            extra={
                "source": self.config.source_name,
                "query": query.keywords,
                "location": query.location,
                "limit": query.limit,
            },
        )

        try:
            leads = await self.retry_with_backoff(
                self._scrape_all_pages,
                query,
                query=f"{query.keywords} {query.location}",
                url=self._build_search_url(query, page=1),
            )
            return leads or []
        except Exception as exc:  # noqa: BLE001
            self._logger.error(
                "JustDial scrape failed permanently: %s",
                exc,
                extra={"source": self.config.source_name},
            )
            return []

    # ------------------------------------------------------------------
    # Pagination loop (Req 13.4, 13.5)
    # ------------------------------------------------------------------

    async def _scrape_all_pages(self, query: SearchQuery) -> list[RawLead]:
        """Iterate through up to MAX_PAGES pages and collect leads.

        Stops early if:
        - The required lead limit is reached.
        - A CAPTCHA / block page is detected (Req 13.6).
        - A page yields no result cards (end of results).
        """
        leads: list[RawLead] = []

        for page_num in range(1, MAX_PAGES + 1):
            if len(leads) >= query.limit:
                break

            url = self._build_search_url(query, page=page_num)
            self._logger.info(
                "Fetching JustDial page %d/%d: %s",
                page_num,
                MAX_PAGES,
                url,
                extra={"source": self.config.source_name, "page": page_num, "url": url},
            )

            try:
                html = await self.fetch_html(url)
            except Exception as exc:  # noqa: BLE001
                self._logger.warning(
                    "Failed to fetch JustDial page %d: %s — stopping pagination",
                    page_num,
                    exc,
                    extra={"source": self.config.source_name, "page": page_num},
                )
                break

            if not html:
                self._logger.warning(
                    "Empty response for JustDial page %d — stopping",
                    page_num,
                    extra={"source": self.config.source_name, "page": page_num},
                )
                break

            # CAPTCHA / block detection (Req 13.6)
            if self._is_captcha_page(html):
                self._logger.warning(
                    "JustDial returned CAPTCHA/block page on page %d — "
                    "returning %d leads collected so far",
                    page_num,
                    len(leads),
                    extra={"source": self.config.source_name, "page": page_num},
                )
                break  # return whatever was collected before the block

            page_leads = self._parse_results_page(html, query, url)

            if not page_leads:
                self._logger.info(
                    "No result cards found on page %d — end of results",
                    page_num,
                    extra={"source": self.config.source_name, "page": page_num},
                )
                break

            leads.extend(page_leads)
            self._logger.info(
                "Page %d: extracted %d leads (total so far: %d)",
                page_num,
                len(page_leads),
                len(leads),
                extra={"source": self.config.source_name, "page": page_num},
            )

            # 3-second inter-page delay (Req 13.5)
            if page_num < MAX_PAGES:
                await asyncio.sleep(PAGE_DELAY_SECONDS)
                # Also add a human-like jitter on top
                await human_delay()

        return leads[: query.limit]

    # ------------------------------------------------------------------
    # HTML parsing (Req 13.2, 13.3)
    # ------------------------------------------------------------------

    def _parse_results_page(
        self,
        html: str,
        query: SearchQuery,
        page_url: str,
    ) -> list[RawLead]:
        """Parse a JustDial results page and extract lead records.

        Uses BeautifulSoup4 (Req 13.2) to locate result cards and extract
        company_name, phone, address, and rating (Req 13.3).  Errors on
        individual cards are logged and skipped so the scrape continues.

        Parameters
        ----------
        html:
            Raw HTML text of the search results page.
        query:
            Original search query (used for city/industry metadata).
        page_url:
            The URL that was fetched (used as source_url in leads).

        Returns
        -------
        list[RawLead]
            Parsed lead records from this page (may be empty).
        """
        soup = BeautifulSoup(html, "html.parser")
        cards = self._find_result_cards(soup)

        if not cards:
            self._logger.debug(
                "No result cards found in HTML (page_url=%s)",
                page_url,
                extra={"source": self.config.source_name},
            )
            return []

        leads: list[RawLead] = []
        for idx, card in enumerate(cards):
            try:
                raw = self._extract_card_data(card)
                if raw.get("company_name"):
                    raw["source"] = "justdial"
                    raw["source_url"] = page_url
                    raw["city"] = query.location or None
                    raw["industry"] = query.keywords or None
                    lead = self.normalize_lead(raw)
                    leads.append(lead)
            except Exception as exc:  # noqa: BLE001
                self._logger.debug(
                    "Error extracting card %d: %s — skipping",
                    idx,
                    exc,
                    extra={"source": self.config.source_name},
                )

        return leads

    def _find_result_cards(self, soup: BeautifulSoup) -> list[Any]:
        """Locate individual result card elements within the soup.

        Tries multiple CSS selector strategies in order of specificity to
        handle JustDial's varying HTML layouts.  Returns the first non-empty
        set of matches.
        """
        # Strategy 1: look inside known container elements
        for container_sel in RESULT_LIST_SELECTORS:
            container = soup.select_one(container_sel)
            if container:
                for card_sel in RESULT_CARD_SELECTORS:
                    cards = container.select(card_sel)
                    if cards:
                        return cards

        # Strategy 2: document-wide search for card elements
        for card_sel in RESULT_CARD_SELECTORS:
            cards = soup.select(card_sel)
            if cards:
                return cards

        # Strategy 3: any <li> tags that look like result entries
        # (JustDial wraps results in <li> with inline data attributes)
        candidates = soup.find_all("li", attrs={"data-info": True})
        if candidates:
            return candidates

        return []

    def _extract_card_data(self, card: Any) -> dict[str, Any]:
        """Extract all available fields from a single result card element.

        Returns a dict whose keys map to ``RawLead`` field names.
        Missing fields are omitted (not set to None) so the caller can
        distinguish "not found" from "explicitly null".
        """
        raw: dict[str, Any] = {}

        # --- company_name (Req 13.3) ---
        name = self._extract_text(card, COMPANY_NAME_SELECTORS)
        if not name:
            # Fallback: check data attributes sometimes used by JustDial
            name = card.get("data-company", "") or card.get("data-name", "")
        raw["company_name"] = _clean_text(name)

        # --- phone (Req 13.3) ---
        # JustDial obfuscates numbers with CSS tricks; we grab whatever is
        # visible in the HTML including tel: href links
        phone = self._extract_phone(card)
        if phone:
            raw["phone"] = phone

        # --- address (Req 13.3) ---
        address = self._extract_text(card, ADDRESS_SELECTORS)
        if not address:
            # Try data attribute fallback
            address = card.get("data-address", "")
        if address:
            raw["address"] = _clean_text(address)

        # --- rating (Req 13.3) ---
        rating = self._extract_rating(card)
        if rating is not None:
            raw["rating"] = rating

        return raw

    # ------------------------------------------------------------------
    # Field extraction helpers
    # ------------------------------------------------------------------

    def _extract_text(self, card: Any, selectors: list[str]) -> str:
        """Return the first non-empty text found by trying *selectors* in order."""
        for sel in selectors:
            try:
                el = card.select_one(sel)
                if el:
                    text = el.get_text(separator=" ", strip=True)
                    if text:
                        return text
            except Exception:
                continue
        return ""

    def _extract_phone(self, card: Any) -> str | None:
        """Extract a phone number from a result card.

        JustDial often encodes phone numbers using:
        - CSS sprite tricks (digits split across spans)
        - ``data-*`` attributes on the card container
        - Standard ``<a href="tel:...">`` links
        - Hidden spans revealed by JS

        We try each strategy and return the first usable number.
        """
        # Strategy 1: tel: href links
        tel_link = card.find("a", href=re.compile(r"^tel:", re.IGNORECASE))
        if tel_link:
            number = tel_link["href"].replace("tel:", "").strip()
            cleaned = _clean_phone(number)
            if cleaned:
                return cleaned

        # Strategy 2: data attributes on the card or its children
        for attr in ("data-phone", "data-mobile", "data-contact", "data-tel"):
            value = card.get(attr, "")
            if value:
                return _clean_phone(value)
            # Also check child elements
            el = card.find(attrs={attr.lstrip("data-"): True})
            if el:
                return _clean_phone(el.get(attr, ""))

        # Strategy 3: CSS selector approach
        for sel in PHONE_SELECTORS:
            try:
                el = card.select_one(sel)
                if el:
                    # Check href first (tel: link)
                    href = el.get("href", "")
                    if href.startswith("tel:"):
                        cleaned = _clean_phone(href.replace("tel:", ""))
                        if cleaned:
                            return cleaned
                    # Then text content
                    text = el.get_text(separator="", strip=True)
                    cleaned = _clean_phone(text)
                    if cleaned:
                        return cleaned
            except Exception:
                continue

        # Strategy 4: scan all text for phone-number-like patterns
        full_text = card.get_text(separator=" ", strip=True)
        return _extract_phone_from_text(full_text)

    def _extract_rating(self, card: Any) -> float | None:
        """Extract a numeric rating from a result card."""
        # Try dedicated rating selectors first
        for sel in RATING_SELECTORS:
            try:
                el = card.select_one(sel)
                if el:
                    # Check aria-label (e.g. "4.5 out of 5")
                    aria = el.get("aria-label", "")
                    if aria:
                        parsed = _parse_float(aria)
                        if parsed is not None:
                            return parsed
                    # Check text content
                    text = el.get_text(strip=True)
                    parsed = _parse_float(text)
                    if parsed is not None:
                        return parsed
            except Exception:
                continue

        # Fallback: check data-rating attribute
        for attr in ("data-rating", "data-stars", "data-score"):
            value = card.get(attr, "")
            if value:
                parsed = _parse_float(value)
                if parsed is not None:
                    return parsed

        return None

    # ------------------------------------------------------------------
    # CAPTCHA detection (Req 13.6)
    # ------------------------------------------------------------------

    def _is_captcha_page(self, html: str) -> bool:
        """Return True if the HTML looks like a CAPTCHA or block page."""
        lower = html.lower()
        return any(signal in lower for signal in CAPTCHA_SIGNALS)

    # ------------------------------------------------------------------
    # URL construction (Req 13.1)
    # ------------------------------------------------------------------

    @staticmethod
    def _build_search_url(query: SearchQuery, page: int = 1) -> str:
        """Construct a JustDial search URL from category and city (Req 13.1).

        JustDial URL patterns:
            Page 1:  ``https://www.justdial.com/{city}/{category}``
            Page N:  ``https://www.justdial.com/{city}/{category}/page-{n}``

        City and category are URL-slugified (spaces → hyphens, lowercased).
        A ``nct-{city}`` suffix is appended for major metros to trigger the
        correct location context on JustDial.

        Parameters
        ----------
        query:
            Search parameters.
        page:
            Page number (1-indexed).

        Returns
        -------
        str
            Fully-qualified JustDial search URL.

        Examples
        --------
        >>> JustDialScraper._build_search_url(
        ...     SearchQuery(keywords="restaurants", location="Mumbai"), page=1
        ... )
        'https://www.justdial.com/Mumbai/restaurants'

        >>> JustDialScraper._build_search_url(
        ...     SearchQuery(keywords="IT Companies", location="Bangalore"), page=2
        ... )
        'https://www.justdial.com/Bangalore/IT-Companies/page-2'
        """
        city = query.location.strip() if query.location else "India"
        category = query.keywords.strip() if query.keywords else "businesses"

        # Slugify: replace spaces/special chars with hyphens
        city_slug = _slugify(city)
        category_slug = _slugify(category)

        if page == 1:
            path = f"/{city_slug}/{category_slug}"
        else:
            path = f"/{city_slug}/{category_slug}/page-{page}"

        return f"{JUSTDIAL_BASE_URL}{path}"


# ---------------------------------------------------------------------------
# Utility / parsing helpers
# ---------------------------------------------------------------------------


def _slugify(text: str) -> str:
    """Convert text to a URL-friendly slug preserving casing for city names.

    JustDial URLs use Title-Case city names but hyphenated multi-word
    categories, e.g. ``/Mumbai/IT-Companies``.
    """
    # Replace spaces and underscores with hyphens; strip non-alphanumeric
    slug = re.sub(r"[\s_]+", "-", text.strip())
    slug = re.sub(r"[^\w\-]", "", slug)
    return slug


def _clean_text(text: str) -> str:
    """Collapse whitespace and strip leading/trailing spaces."""
    return re.sub(r"\s+", " ", text).strip()


def _clean_phone(text: str | None) -> str | None:
    """Strip labels and non-numeric junk from a phone string.

    Returns ``None`` if the cleaned result is too short to be a real number.
    """
    if not text:
        return None
    # Remove common label prefixes
    cleaned = re.sub(
        r"^(Phone|Tel|Mobile|Mob|Fax|Call|Contact)[\s:.\-]*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    # Keep digits, plus sign, spaces, hyphens, parentheses
    cleaned = re.sub(r"[^\d\+\s\-\(\)]", "", cleaned).strip()
    # Must have at least 7 digits to be meaningful
    digit_count = sum(c.isdigit() for c in cleaned)
    return cleaned if digit_count >= 7 else None


def _extract_phone_from_text(text: str) -> str | None:
    """Find the first phone-number-like pattern in a block of text.

    Matches common Indian phone number formats:
    - 10-digit mobile: 9876543210
    - With country code: +91 98765 43210
    - Landline: 044-12345678
    """
    pattern = re.compile(
        r"(?:\+91[\s\-]?)?"       # optional India country code
        r"(?:\(?0?\d{2,4}\)?[\s\-]?)?"  # optional STD/area code
        r"\d{4,5}[\s\-]?\d{4,5}"   # core number
    )
    match = pattern.search(text)
    if match:
        return _clean_phone(match.group(0))
    return None


def _parse_float(text: str | None) -> float | None:
    """Extract the first floating-point number from *text*."""
    if not text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            pass
    return None
