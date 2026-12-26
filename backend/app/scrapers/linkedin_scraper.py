"""LinkedIn company page scraper using Playwright with an authenticated session.

Searches LinkedIn company pages by company name and extracts company metadata.
Uses a saved browser session (cookie-based) to access content that requires
authentication.

Block-detection logic:
- HTTP 429 or redirect to login/challenge page → pause 10 minutes (Req 15.4)

Rate limiting:
- Maximum 5 requests per minute (Req 15.3)

Requirements: 15.1, 15.2, 15.3, 15.4, 15.5
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from pathlib import Path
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

# LinkedIn rate limit: 5 requests per minute (Req 15.3)
LINKEDIN_RATE_LIMIT_MAX_REQUESTS: int = 5
LINKEDIN_RATE_LIMIT_WINDOW_SECONDS: int = 60

# How long to pause when LinkedIn blocks requests (Req 15.4)
BLOCK_PAUSE_SECONDS: float = 600.0  # 10 minutes

# Default path for the saved Playwright browser session (cookies + storage)
DEFAULT_SESSION_PATH: str = os.environ.get(
    "LINKEDIN_SESSION_PATH",
    str(Path.home() / ".linkedin_session" / "session.json"),
)

# Page load timeout in milliseconds
PAGE_LOAD_TIMEOUT_MS: int = 30_000  # 30 s

# LinkedIn search URL templates
LINKEDIN_SEARCH_URL = (
    "https://www.linkedin.com/search/results/companies/"
    "?keywords={keywords}&origin=GLOBAL_SEARCH_HEADER"
)

# Selectors for the company search results page
SEARCH_RESULT_CARD_SELECTOR = "ul.reusable-search__entity-result-list li"
COMPANY_NAME_SELECTOR = "span.entity-result__title-text a"
COMPANY_LINK_SELECTOR = "a.app-aware-link[href*='/company/']"

# Selectors for the individual company page
COMPANY_PAGE_NAME_SELECTOR = "h1.org-top-card-summary__title"
COMPANY_INDUSTRY_SELECTOR = "div.org-top-card-summary-info-list div:first-child"
COMPANY_EMPLOYEE_COUNT_SELECTOR = "a[href*='facetCurrentFunction'] span"
COMPANY_WEBSITE_SELECTOR = "a.link-without-visited-state[data-control-name='topcard_website']"

# URL patterns that indicate LinkedIn is blocking or requires re-authentication
BLOCK_URL_PATTERNS: list[str] = [
    "/authwall",
    "/login",
    "/checkpoint",
    "/challenge",
    "linkedin.com/uas/login",
]

# Text patterns in page content that indicate blocking
BLOCK_CONTENT_SIGNALS: list[str] = [
    "join now to see",
    "sign in",
    "rate limit",
    "too many requests",
    "verify your identity",
    "unusual activity",
]


# ---------------------------------------------------------------------------
# LinkedInScraper
# ---------------------------------------------------------------------------


class LinkedInScraper(BaseScraper):
    """Scrape company data from LinkedIn using an authenticated Playwright session.

    Extends ``BaseScraper`` with LinkedIn-specific rate limiting (5 req/min),
    block detection, and 10-minute pause-on-block behaviour.

    Requires a saved Playwright browser session at ``session_path`` (a JSON
    file produced by ``browser_context.storage_state()``).  Without a valid
    session the scraper cannot access company pages.

    Usage::

        scraper = LinkedInScraper(session_path="/path/to/session.json")
        query = SearchQuery(keywords="Acme Corp", limit=10)
        leads = await scraper.search(query)

    The returned ``RawLead`` records include LinkedIn-specific fields in
    ``extra_data``:

    - ``employee_count`` — raw employee range string from the company page
    - ``linkedin_url`` — canonical LinkedIn company page URL

    Requirements: 15.1, 15.2, 15.3, 15.4, 15.5
    """

    def __init__(
        self,
        session_path: str | None = None,
        config: ScraperConfig | None = None,
    ) -> None:
        """Create a new ``LinkedInScraper``.

        Parameters
        ----------
        session_path:
            Path to a JSON file containing the saved Playwright storage state
            (cookies and localStorage) for an authenticated LinkedIn session.
            Defaults to the ``LINKEDIN_SESSION_PATH`` environment variable or
            ``~/.linkedin_session/session.json``.
        config:
            Optional ``ScraperConfig`` override.  If not provided a sensible
            LinkedIn-specific default is created automatically.
        """
        # Build default LinkedIn config: 5 req/min (Req 15.3)
        default_config = ScraperConfig(
            source_name="linkedin",
            rate_limit_max_requests=LINKEDIN_RATE_LIMIT_MAX_REQUESTS,
            rate_limit_window_seconds=LINKEDIN_RATE_LIMIT_WINDOW_SECONDS,
            # Playwright manages its own HTTP stack; robots.txt check not applicable
            respect_robots=False,
        )
        super().__init__(config or default_config)

        self.session_path: str = session_path or DEFAULT_SESSION_PATH

    # ------------------------------------------------------------------
    # Public interface (required by BaseScraper)
    # ------------------------------------------------------------------

    async def search(self, query: SearchQuery) -> list[RawLead]:
        """Search LinkedIn company pages and return normalised leads.

        Searches LinkedIn for companies matching *query.keywords* (Req 15.1),
        visits each company page, extracts ``company_name``, ``employee_count``,
        ``industry``, ``website``, and ``linkedin_url`` (Req 15.2), and
        returns up to *query.limit* leads.

        Uses Playwright with a saved authenticated session (Req 15.5).
        Respects the 5 req/min rate limit (Req 15.3) and pauses for 10 minutes
        if LinkedIn blocks any request (Req 15.4).

        Parameters
        ----------
        query:
            Search parameters.  ``keywords`` should be a company name or
            search term; ``limit`` caps the number of leads returned.

        Returns
        -------
        list[RawLead]
            Normalised lead records (may be empty).
        """
        search_url = LINKEDIN_SEARCH_URL.format(
            keywords=query.keywords.replace(" ", "%20")
        )
        self._logger.info(
            "Starting LinkedIn scrape: query=%r limit=%d url=%s",
            query.keywords,
            query.limit,
            search_url,
            extra={
                "source": self.config.source_name,
                "query": query.keywords,
                "limit": query.limit,
            },
        )

        try:
            leads = await self.retry_with_backoff(
                self._scrape,
                query,
                search_url,
                query=query.keywords,
                url=search_url,
            )
            return leads or []
        except Exception as exc:  # noqa: BLE001
            self._logger.error(
                "LinkedIn scrape failed permanently: %s",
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
        """Open an authenticated browser session, search, and collect leads.

        Requires Playwright (Req 15.5).  Uses ``self.session_path`` to load
        a saved storage state (cookies + localStorage) so that LinkedIn treats
        requests as coming from an authenticated user.
        """
        # Import here so the module loads even without Playwright installed (Req 15.5)
        from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout  # noqa: PLC0415

        if not Path(self.session_path).exists():
            raise FileNotFoundError(
                f"LinkedIn session file not found: {self.session_path!r}. "
                "Save a Playwright storage state first:\n"
                "  context.storage_state(path=session_path)"
            )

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

            # Load saved session — this restores cookies and localStorage so
            # LinkedIn treats the browser as already authenticated (Req 15.5)
            context = await browser.new_context(
                storage_state=self.session_path,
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

            leads: list[RawLead] = []

            try:
                # Acquire rate-limit slot before navigating (Req 15.3)
                await self.rate_limiter.acquire()
                await page.goto(
                    search_url,
                    timeout=PAGE_LOAD_TIMEOUT_MS,
                    wait_until="domcontentloaded",
                )
                await human_delay()

                # Check for block / auth-wall immediately after navigation (Req 15.4)
                if await self._is_blocked(page):
                    await self._handle_block(page, search_url)
                    # After pause, raise so retry_with_backoff retries the whole scrape
                    raise RuntimeError("LinkedIn block detected — retrying after pause")

                # Collect company page URLs from the search results (Req 15.1)
                company_urls = await self._extract_company_urls(page, query.limit)
                self._logger.info(
                    "Found %d company URLs from search results",
                    len(company_urls),
                    extra={"source": self.config.source_name},
                )

                # Visit each company page and extract fields (Req 15.2)
                for company_url in company_urls[: query.limit]:
                    lead = await self._scrape_company_page(page, company_url)
                    if lead is not None:
                        leads.append(lead)
                    # Human-like delay between page visits (Req 15.3 / Req 11.6)
                    await human_delay()

            except RuntimeError:
                # Re-raise so retry_with_backoff handles it
                raise
            except Exception as exc:  # noqa: BLE001
                self._logger.warning(
                    "Unexpected error during LinkedIn scrape: %s",
                    exc,
                    extra={"source": self.config.source_name},
                )
                raise
            finally:
                await context.close()
                await browser.close()

        return leads

    # ------------------------------------------------------------------
    # Company URL extraction
    # ------------------------------------------------------------------

    async def _extract_company_urls(
        self,
        page: Any,
        limit: int,
    ) -> list[str]:
        """Extract company page URLs from the LinkedIn search results page.

        Returns up to *limit* unique LinkedIn company URLs.
        """
        from playwright.async_api import TimeoutError as PlaywrightTimeout  # noqa: PLC0415

        urls: list[str] = []

        try:
            await page.wait_for_selector(
                SEARCH_RESULT_CARD_SELECTOR,
                timeout=PAGE_LOAD_TIMEOUT_MS,
            )
        except PlaywrightTimeout:
            self._logger.warning(
                "Timed out waiting for search result cards",
                extra={"source": self.config.source_name},
            )
            return urls

        # Grab all anchor tags pointing to company pages
        anchors = await page.query_selector_all(
            "a.app-aware-link[href*='/company/']"
        )

        seen: set[str] = set()
        for anchor in anchors:
            href = await anchor.get_attribute("href")
            if not href:
                continue
            # Normalise to the canonical company page root
            match = re.match(r"(https://www\.linkedin\.com/company/[^/?#]+)", href)
            if match:
                canonical = match.group(1)
                if canonical not in seen:
                    seen.add(canonical)
                    urls.append(canonical)
            if len(urls) >= limit:
                break

        return urls

    # ------------------------------------------------------------------
    # Company page data extraction
    # ------------------------------------------------------------------

    async def _scrape_company_page(
        self,
        page: Any,
        company_url: str,
    ) -> RawLead | None:
        """Visit *company_url* and extract the required fields (Req 15.2).

        Returns a ``RawLead`` with:
        - ``company_name``
        - ``industry``
        - ``website``
        - ``source``
        - ``source_url`` (the LinkedIn URL)
        - ``extra_data["employee_count"]``
        - ``extra_data["linkedin_url"]``

        Returns ``None`` if the page is blocked or the company name cannot
        be extracted.
        """
        from playwright.async_api import TimeoutError as PlaywrightTimeout  # noqa: PLC0415

        # Acquire rate-limit slot before each page navigation (Req 15.3)
        await self.rate_limiter.acquire()

        self._logger.debug(
            "Visiting company page: %s",
            company_url,
            extra={"source": self.config.source_name, "url": company_url},
        )

        try:
            await page.goto(
                company_url,
                timeout=PAGE_LOAD_TIMEOUT_MS,
                wait_until="domcontentloaded",
            )
            await human_delay()

            # Check for block after navigation (Req 15.4)
            if await self._is_blocked(page):
                await self._handle_block(page, company_url)
                raise RuntimeError(
                    f"LinkedIn block on company page: {company_url}"
                )

            # Extract each field, tolerating missing selectors gracefully
            company_name = await self._get_text(page, COMPANY_PAGE_NAME_SELECTOR)
            if not company_name:
                # Fallback: derive from URL slug
                slug = company_url.rstrip("/").split("/")[-1]
                company_name = slug.replace("-", " ").title()

            industry = await self._get_text(page, COMPANY_INDUSTRY_SELECTOR)
            employee_count = await self._extract_employee_count(page)
            website = await self._extract_website(page)

            lead = self.normalize_lead(
                {
                    "company_name": company_name,
                    "industry": industry or None,
                    "website": website or None,
                    "source": "linkedin",
                    "source_url": company_url,
                    "employee_count": employee_count or None,
                    "linkedin_url": company_url,
                }
            )
            self._logger.info(
                "Extracted lead: company=%r industry=%r website=%r employees=%r",
                company_name,
                industry,
                website,
                employee_count,
                extra={"source": self.config.source_name, "url": company_url},
            )
            return lead

        except RuntimeError:
            raise
        except PlaywrightTimeout:
            self._logger.warning(
                "Timed out loading company page: %s",
                company_url,
                extra={"source": self.config.source_name, "url": company_url},
            )
            return None
        except Exception as exc:  # noqa: BLE001
            self._logger.warning(
                "Failed to extract data from %s: %s",
                company_url,
                exc,
                extra={"source": self.config.source_name, "url": company_url},
            )
            return None

    async def _extract_employee_count(self, page: Any) -> str | None:
        """Extract the employee count / range string from the company page.

        LinkedIn renders this inside multiple possible elements depending on
        the page variant.  Tries several selectors and returns the first match.
        """
        selectors = [
            # Insight block below the overview section
            "a[href*='currentCompany'] ~ span",
            "div.org-about-company-module__company-size-definition-text",
            "dt:has-text('Company size') + dd",
            # Generic catch-all for the numeric employee figure
            "span[class*='t-bold']:has-text('employees')",
        ]
        for sel in selectors:
            text = await self._get_text(page, sel)
            if text:
                return text.strip()
        return None

    async def _extract_website(self, page: Any) -> str | None:
        """Extract the company website URL from the company page."""
        selectors = [
            COMPANY_WEBSITE_SELECTOR,
            "a[data-control-name='topcard_website']",
            "a[href]:has-text('Website')",
            # About section link
            "section.org-page-details-module a[href^='http']",
        ]
        for sel in selectors:
            href = await self._get_attribute(page, sel, "href")
            if href and "linkedin.com" not in href:
                return href
        return None

    # ------------------------------------------------------------------
    # Block detection and handling (Req 15.4)
    # ------------------------------------------------------------------

    async def _is_blocked(self, page: Any) -> bool:
        """Return True if LinkedIn is blocking or requiring re-authentication.

        Checks:
        1. Current URL contains a block/login pattern (Req 15.4).
        2. HTTP-level 429 is detected via page content.
        3. Visible page text includes known block signals.
        """
        current_url = page.url.lower()

        # URL-based detection (login wall, challenge, auth wall)
        for pattern in BLOCK_URL_PATTERNS:
            if pattern in current_url:
                self._logger.warning(
                    "Block URL pattern %r detected in %s",
                    pattern,
                    page.url,
                    extra={"source": self.config.source_name},
                )
                return True

        # Content-based detection
        try:
            body_text = await page.evaluate("document.body.innerText || ''")
            body_lower = body_text.lower()
            for signal in BLOCK_CONTENT_SIGNALS:
                if signal in body_lower:
                    self._logger.warning(
                        "Block signal %r found in page content",
                        signal,
                        extra={"source": self.config.source_name},
                    )
                    return True
        except Exception:  # noqa: BLE001
            pass

        return False

    async def _handle_block(self, page: Any, url: str) -> None:
        """Log the block event and pause for 10 minutes (Req 15.4)."""
        self._logger.warning(
            "LinkedIn blocked request to %s — pausing for %.0f seconds (%.0f minutes)",
            url,
            BLOCK_PAUSE_SECONDS,
            BLOCK_PAUSE_SECONDS / 60,
            extra={
                "source": self.config.source_name,
                "url": url,
                "pause_seconds": BLOCK_PAUSE_SECONDS,
            },
        )
        await asyncio.sleep(BLOCK_PAUSE_SECONDS)

    # ------------------------------------------------------------------
    # Playwright DOM helpers
    # ------------------------------------------------------------------

    async def _get_text(self, page: Any, selector: str) -> str:
        """Return the trimmed inner text of the first matching element, or ''."""
        try:
            element = await page.query_selector(selector)
            if element is None:
                return ""
            text = await element.inner_text()
            return text.strip() if text else ""
        except Exception:  # noqa: BLE001
            return ""

    async def _get_attribute(
        self, page: Any, selector: str, attr: str
    ) -> str:
        """Return the value of *attr* on the first matching element, or ''."""
        try:
            element = await page.query_selector(selector)
            if element is None:
                return ""
            value = await element.get_attribute(attr)
            return value.strip() if value else ""
        except Exception:  # noqa: BLE001
            return ""
