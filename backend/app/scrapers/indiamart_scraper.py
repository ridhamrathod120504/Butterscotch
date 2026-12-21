"""IndiaMART lead scraper using BeautifulSoup4 for HTML parsing.

Scrapes supplier/business leads from IndiaMART directory search results,
extracting company names, contact persons, phone numbers, emails, cities,
and product categories.  Detects GST-verified badges so the downstream
scoring service can boost quality for verified suppliers.

Requirements: 14.1, 14.2, 14.3, 14.4, 14.5
"""

from __future__ import annotations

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

INDIAMART_SEARCH_URL = "https://dir.indiamart.com/search.mp"

# Maximum leads to collect per search query (Req 14.5)
MAX_LEADS: int = 50

# ---------------------------------------------------------------------------
# CSS selectors — IndiaMART HTML structure
#
# IndiaMART renders supplier cards server-side under a results container.
# Selectors are ordered from most specific to broadest fallback.
# ---------------------------------------------------------------------------

# Top-level result list containers
RESULT_CONTAINER_SELECTORS: list[str] = [
    "div#catProdList",
    "div.catProdList",
    "div#listingCon",
    "div.listing-container",
    "div#listing",
    "div.search-results",
]

# Individual supplier card selectors
SUPPLIER_CARD_SELECTORS: list[str] = [
    "div.producttile",
    "div.product-tile",
    "div[class*='product-tile']",
    "div[class*='producttile']",
    "div.supplier-card",
    "div.company-block",
    "div[class*='company']",
    "li.supplier",
    "div.imp-sec",
    "div.company",
]

# Field-level selectors within a card
COMPANY_NAME_SELECTORS: list[str] = [
    "span.companyname",
    "a.company-name",
    "h3.company-name",
    "div.company-name",
    "span[class*='companyname']",
    "span[class*='company-name']",
    "a[class*='company']",
    "h3",
    "h2",
]

CONTACT_PERSON_SELECTORS: list[str] = [
    "span.contact-person",
    "div.contact-person",
    "p.contact-person",
    "span[class*='contact-person']",
    "span.person-name",
    "span[class*='person']",
    "div[class*='contact-info'] span",
]

PHONE_SELECTORS: list[str] = [
    "a[href^='tel:']",
    "span.phone",
    "span.mobile",
    "div.phone",
    "span[class*='phone']",
    "span[class*='mobile']",
    "span[class*='contact']",
    "a[class*='callnow']",
    "span.call",
]

EMAIL_SELECTORS: list[str] = [
    "a[href^='mailto:']",
    "span.email",
    "div.email",
    "span[class*='email']",
    "a[class*='email']",
]

CITY_SELECTORS: list[str] = [
    "span.city",
    "span.location",
    "div.city",
    "span[class*='city']",
    "span[class*='location']",
    "div[class*='location']",
    "p.location",
]

CATEGORIES_SELECTORS: list[str] = [
    "div.prod-name",
    "span.prod-name",
    "div.product-name",
    "span.product-name",
    "div[class*='prod-name']",
    "span[class*='prod-name']",
    "div.categories",
    "span.categories",
    "ul.products li",
    "div.products",
    "span.product",
]

# Phrases that indicate a GST-verified badge (Req 14.4)
GST_VERIFIED_SIGNALS: list[str] = [
    "gst verified",
    "gstin verified",
    "gst",
    "verified supplier",
    "trust seal",
]


# ---------------------------------------------------------------------------
# IndiaMART Scraper
# ---------------------------------------------------------------------------


class IndiaMARTScraper(BaseScraper):
    """Scrape supplier leads from IndiaMART directory search.

    Extends ``BaseScraper`` to inherit rate limiting, user-agent rotation,
    retry-with-backoff, and lead normalisation.  Uses ``httpx`` (via
    ``BaseScraper.fetch_html``) and ``BeautifulSoup4`` for HTML parsing since
    IndiaMART serves server-rendered HTML (Req 14.2).

    Usage::

        scraper = IndiaMARTScraper()
        query = SearchQuery(keywords="steel pipes", location="Mumbai", limit=50)
        leads = await scraper.search(query)
    """

    def __init__(self, config: ScraperConfig | None = None) -> None:
        default_config = ScraperConfig(
            source_name="indiamart",
            respect_robots=True,
        )
        super().__init__(config or default_config)

    # ------------------------------------------------------------------
    # Public interface (required by BaseScraper)
    # ------------------------------------------------------------------

    async def search(self, query: SearchQuery) -> list[RawLead]:
        """Execute an IndiaMART search and return normalised leads.

        Constructs a search URL from *query.keywords* (Req 14.1), fetches
        and parses HTML using BeautifulSoup4 (Req 14.2), extracts
        company_name, contact_person, phone, email, city, and categories
        (Req 14.3), detects GST-verified badges (Req 14.4), and stops at
        50 leads (Req 14.5).

        Parameters
        ----------
        query:
            Search parameters.  ``keywords`` should describe the product or
            service; ``limit`` caps returned leads (max 50).

        Returns
        -------
        list[RawLead]
            Normalised lead records (may be empty).
        """
        effective_limit = min(query.limit, MAX_LEADS)

        self._logger.info(
            "Starting IndiaMART scrape: query=%r limit=%d",
            query.keywords,
            effective_limit,
            extra={
                "source": self.config.source_name,
                "query": query.keywords,
                "limit": effective_limit,
            },
        )

        try:
            leads = await self.retry_with_backoff(
                self._scrape,
                query,
                effective_limit,
                query=query.keywords,
                url=self._build_search_url(query),
            )
            return leads or []
        except Exception as exc:  # noqa: BLE001
            self._logger.error(
                "IndiaMART scrape failed permanently: %s",
                exc,
                extra={"source": self.config.source_name},
            )
            return []

    # ------------------------------------------------------------------
    # Core scraping logic
    # ------------------------------------------------------------------

    async def _scrape(
        self, query: SearchQuery, effective_limit: int
    ) -> list[RawLead]:
        """Fetch the search page and extract up to *effective_limit* leads."""
        url = self._build_search_url(query)

        self._logger.info(
            "Fetching IndiaMART search URL: %s",
            url,
            extra={"source": self.config.source_name, "url": url},
        )

        html = await self.fetch_html(url)
        if not html:
            self._logger.warning(
                "Empty response from IndiaMART — returning no leads",
                extra={"source": self.config.source_name},
            )
            return []

        # Human-like pause after page load (Req 11.6)
        await human_delay()

        leads = self._parse_results_page(html, query, url)
        limited = leads[:effective_limit]

        self._logger.info(
            "IndiaMART: extracted %d leads (capped at %d)",
            len(limited),
            effective_limit,
            extra={"source": self.config.source_name, "total": len(limited)},
        )
        return limited

    # ------------------------------------------------------------------
    # HTML parsing (Req 14.2, 14.3)
    # ------------------------------------------------------------------

    def _parse_results_page(
        self,
        html: str,
        query: SearchQuery,
        page_url: str,
    ) -> list[RawLead]:
        """Parse an IndiaMART results page and extract lead records.

        Uses BeautifulSoup4 (Req 14.2) to locate supplier cards and extract
        company_name, contact_person, phone, email, city, and categories
        (Req 14.3).  Errors on individual cards are logged and skipped.

        Parameters
        ----------
        html:
            Raw HTML text of the search results page.
        query:
            Original search query (used for metadata).
        page_url:
            The URL that was fetched (used as source_url in leads).

        Returns
        -------
        list[RawLead]
            Parsed lead records (may be empty).
        """
        soup = BeautifulSoup(html, "html.parser")
        cards = self._find_supplier_cards(soup)

        if not cards:
            self._logger.debug(
                "No supplier cards found in IndiaMART HTML (url=%s)",
                page_url,
                extra={"source": self.config.source_name},
            )
            return []

        leads: list[RawLead] = []
        for idx, card in enumerate(cards):
            try:
                raw = self._extract_card_data(card, query, page_url)
                if raw.get("company_name"):
                    lead = self.normalize_lead(raw)
                    leads.append(lead)
            except Exception as exc:  # noqa: BLE001
                self._logger.debug(
                    "Error extracting IndiaMART card %d: %s — skipping",
                    idx,
                    exc,
                    extra={"source": self.config.source_name},
                )

        return leads

    def _find_supplier_cards(self, soup: BeautifulSoup) -> list[Any]:
        """Locate individual supplier card elements in the soup.

        Tries multiple CSS selector strategies in order of specificity to
        handle IndiaMART's varying HTML layouts.
        """
        # Strategy 1: search inside known container elements
        for container_sel in RESULT_CONTAINER_SELECTORS:
            container = soup.select_one(container_sel)
            if container:
                for card_sel in SUPPLIER_CARD_SELECTORS:
                    cards = container.select(card_sel)
                    if cards:
                        return cards

        # Strategy 2: document-wide card search
        for card_sel in SUPPLIER_CARD_SELECTORS:
            cards = soup.select(card_sel)
            if cards:
                return cards

        # Strategy 3: any div with common IndiaMART data attributes
        candidates = soup.find_all(
            "div",
            attrs=lambda attrs: attrs and any(
                k.startswith("data-") for k in attrs
            ),
        )
        # Filter to those that have company-name-like children
        result = []
        for c in candidates:
            if c.find(True, class_=lambda cls: cls and "company" in " ".join(cls).lower()):
                result.append(c)
        if result:
            return result

        return []

    # ------------------------------------------------------------------
    # Card data extraction (Req 14.3, 14.4)
    # ------------------------------------------------------------------

    def _extract_card_data(
        self,
        card: Any,
        query: SearchQuery,
        page_url: str,
    ) -> dict[str, Any]:
        """Extract all available fields from a single supplier card.

        Returns a dict whose keys map to ``RawLead`` field names plus
        ``gst_verified`` (a bool stored in ``extra_data`` for the scoring
        service to consume).

        Parameters
        ----------
        card:
            A BeautifulSoup element representing one supplier card.
        query:
            Original search query for metadata fallback.
        page_url:
            URL of the results page.

        Returns
        -------
        dict[str, Any]
            Raw lead data ready for ``normalize_lead()``.
        """
        raw: dict[str, Any] = {}

        # --- company_name (Req 14.3) ---
        name = self._extract_text(card, COMPANY_NAME_SELECTORS)
        if not name:
            name = card.get("data-company", "") or card.get("data-name", "")
        raw["company_name"] = _clean_text(name)

        # --- contact_person (Req 14.3) ---
        contact = self._extract_text(card, CONTACT_PERSON_SELECTORS)
        if contact:
            raw["contact_person"] = _clean_text(contact)

        # --- phone (Req 14.3) ---
        phone = self._extract_phone(card)
        if phone:
            raw["phone"] = phone

        # --- email (Req 14.3) ---
        email = self._extract_email(card)
        if email:
            raw["email"] = email

        # --- city (Req 14.3) ---
        city = self._extract_text(card, CITY_SELECTORS)
        if not city and query.location:
            city = query.location
        if city:
            raw["city"] = _clean_text(city)

        # --- categories / industry (Req 14.3) ---
        categories = self._extract_categories(card)
        if categories:
            # Store the list in extra_data; also set industry to the primary one
            raw["industry"] = categories[0]
            raw["categories"] = categories  # will land in extra_data

        # --- source metadata ---
        raw["source"] = "indiamart"
        raw["source_url"] = page_url

        # --- GST-verified badge (Req 14.4) ---
        # Store as a bool in extra_data; scoring service uses this to boost score
        raw["gst_verified"] = self._is_gst_verified(card)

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
        """Extract a phone/mobile number from a supplier card.

        IndiaMART may encode numbers in:
        - ``<a href="tel:...">`` links
        - ``data-*`` attributes
        - Visible text in phone/contact spans
        - Obfuscated spans (numbers split across elements)
        """
        # Strategy 1: tel: href links
        tel_link = card.find("a", href=re.compile(r"^tel:", re.IGNORECASE))
        if tel_link:
            number = tel_link["href"].replace("tel:", "").strip()
            cleaned = _clean_phone(number)
            if cleaned:
                return cleaned

        # Strategy 2: data attributes
        for attr in ("data-phone", "data-mobile", "data-contact", "data-tel"):
            value = card.get(attr, "")
            if value:
                return _clean_phone(value)

        # Strategy 3: CSS selectors
        for sel in PHONE_SELECTORS:
            try:
                el = card.select_one(sel)
                if el:
                    href = el.get("href", "")
                    if href.startswith("tel:"):
                        cleaned = _clean_phone(href.replace("tel:", ""))
                        if cleaned:
                            return cleaned
                    text = el.get_text(separator="", strip=True)
                    cleaned = _clean_phone(text)
                    if cleaned:
                        return cleaned
            except Exception:
                continue

        # Strategy 4: scan full card text for phone patterns
        full_text = card.get_text(separator=" ", strip=True)
        return _extract_phone_from_text(full_text)

    def _extract_email(self, card: Any) -> str | None:
        """Extract an email address from a supplier card if visible."""
        # Strategy 1: mailto: href links
        mailto_link = card.find("a", href=re.compile(r"^mailto:", re.IGNORECASE))
        if mailto_link:
            email = mailto_link["href"].replace("mailto:", "").strip()
            if _is_valid_email(email):
                return email.lower()

        # Strategy 2: CSS selectors
        for sel in EMAIL_SELECTORS:
            try:
                el = card.select_one(sel)
                if el:
                    href = el.get("href", "")
                    if href.startswith("mailto:"):
                        email = href.replace("mailto:", "").strip()
                        if _is_valid_email(email):
                            return email.lower()
                    text = el.get_text(strip=True)
                    if _is_valid_email(text):
                        return text.lower()
            except Exception:
                continue

        # Strategy 3: regex scan through full card text
        full_text = card.get_text(separator=" ", strip=True)
        return _extract_email_from_text(full_text)

    def _extract_categories(self, card: Any) -> list[str]:
        """Extract product/service categories listed on the supplier card."""
        categories: list[str] = []

        for sel in CATEGORIES_SELECTORS:
            try:
                elements = card.select(sel)
                if elements:
                    for el in elements:
                        text = _clean_text(el.get_text(separator=" ", strip=True))
                        if text and text not in categories:
                            categories.append(text)
                    if categories:
                        break
            except Exception:
                continue

        return categories

    # ------------------------------------------------------------------
    # GST-verified badge detection (Req 14.4)
    # ------------------------------------------------------------------

    def _is_gst_verified(self, card: Any) -> bool:
        """Return True if the supplier card shows a GST-verified badge.

        IndiaMART surfaces GST verification through badge images, icon
        elements, aria-labels, or text content.  We check all of these.
        """
        # Check alt/title attributes on images (badge icons)
        for img in card.find_all("img"):
            alt = (img.get("alt", "") or "").lower()
            title = (img.get("title", "") or "").lower()
            if any(sig in alt or sig in title for sig in GST_VERIFIED_SIGNALS):
                return True

        # Check span/div class names and text content
        for tag in card.find_all(True):
            class_str = " ".join(tag.get("class", [])).lower()
            if any(sig in class_str for sig in GST_VERIFIED_SIGNALS):
                return True

            # Also check aria-label
            aria = (tag.get("aria-label", "") or "").lower()
            if any(sig in aria for sig in GST_VERIFIED_SIGNALS):
                return True

        # Last resort: scan visible text in a targeted area
        # Only scan dedicated badge/verification sections to avoid false positives
        badge_containers = card.find_all(
            True,
            class_=lambda cls: cls and any(
                word in " ".join(cls).lower()
                for word in ("badge", "verify", "trust", "gst", "seal")
            ),
        )
        for container in badge_containers:
            text = container.get_text(separator=" ", strip=True).lower()
            if any(sig in text for sig in GST_VERIFIED_SIGNALS):
                return True

        return False

    # ------------------------------------------------------------------
    # URL construction (Req 14.1)
    # ------------------------------------------------------------------

    @staticmethod
    def _build_search_url(query: SearchQuery) -> str:
        """Construct an IndiaMART directory search URL from keywords.

        URL format (Req 14.1):
            ``https://dir.indiamart.com/search.mp?ss={keyword}&prdsrc=1``

        Parameters
        ----------
        query:
            Search parameters.  ``keywords`` drives the ``ss`` query param.

        Returns
        -------
        str
            Fully-qualified IndiaMART search URL.

        Examples
        --------
        >>> IndiaMARTScraper._build_search_url(
        ...     SearchQuery(keywords="steel pipes")
        ... )
        'https://dir.indiamart.com/search.mp?ss=steel+pipes&prdsrc=1'
        """
        keyword = query.keywords.strip() if query.keywords else ""
        params: dict[str, str] = {
            "ss": keyword,
            "prdsrc": "1",
        }
        # Append location as a refinement parameter when provided
        if query.location:
            params["biz"] = query.location.strip()

        query_string = urllib.parse.urlencode(params)
        return f"{INDIAMART_SEARCH_URL}?{query_string}"


# ---------------------------------------------------------------------------
# Utility / parsing helpers
# ---------------------------------------------------------------------------


def _clean_text(text: str) -> str:
    """Collapse whitespace and strip leading/trailing spaces."""
    return re.sub(r"\s+", " ", text).strip()


def _clean_phone(text: str | None) -> str | None:
    """Strip labels and non-numeric junk from a phone string.

    Returns ``None`` if the cleaned result is too short to be a real number.
    """
    if not text:
        return None
    cleaned = re.sub(
        r"^(Phone|Tel|Mobile|Mob|Fax|Call|Contact|Ph)[\s:.\-]*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"[^\d\+\s\-\(\)]", "", cleaned).strip()
    digit_count = sum(c.isdigit() for c in cleaned)
    return cleaned if digit_count >= 7 else None


def _extract_phone_from_text(text: str) -> str | None:
    """Find the first phone-number-like pattern in a block of text.

    Matches common Indian phone number formats:
    - 10-digit mobile: 9876543210
    - With country code: +91 98765 43210
    - Landline with STD code: 044-12345678
    """
    pattern = re.compile(
        r"(?:\+91[\s\-]?)?"
        r"(?:\(?0?\d{2,4}\)?[\s\-]?)?"
        r"\d{4,5}[\s\-]?\d{4,5}"
    )
    match = pattern.search(text)
    if match:
        return _clean_phone(match.group(0))
    return None


def _is_valid_email(text: str | None) -> bool:
    """Return True if *text* looks like a syntactically valid email address."""
    if not text:
        return False
    return bool(re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", text.strip()))


def _extract_email_from_text(text: str) -> str | None:
    """Find the first email-address-like pattern in a block of text."""
    match = re.search(r"[^\s@]+@[^\s@]+\.[^\s@]+", text)
    if match:
        email = match.group(0).strip().rstrip(".,;")
        return email.lower() if _is_valid_email(email) else None
    return None
