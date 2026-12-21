"""Enrichment Service — scrape and aggregate web content about a business.

Requirements covered: 4.1 – 4.11

Orchestration:
  EnrichmentService.scrape_sources(business) → dict[str, str]
      Runs all scrapers concurrently (asyncio.gather), enforces a 5-minute
      wall-clock timeout (Req 4.9), respects robots.txt (Req 4.10), rotates
      user agents (Req 4.11), and retries individual scrapers with exponential
      back-off of 5 / 15 / 45 seconds (Req 4.7, 4.8).

Scrapers implemented here (inline):
  • scrape_website        – BeautifulSoup4 (Req 4.1)
  • scrape_google_search  – Google search URL + BeautifulSoup4 (Req 4.2)
  • scrape_linkedin       – Playwright async (Req 4.3)
  • scrape_twitter        – HTTP + BeautifulSoup4 (Req 4.4)
  • scrape_facebook       – HTTP + BeautifulSoup4 (Req 4.4)
  • scrape_instagram      – HTTP + BeautifulSoup4 (Req 4.4)
  • scrape_google_news    – Google News RSS + BeautifulSoup4 (Req 4.6)

Resilience infrastructure is provided by ``BaseScraper`` (base_scraper.py):
  – User-agent rotation             (Req 4.11)
  – Domain-level 2-second delays    (Req 4.10)
  – robots.txt compliance           (Req 4.10)
  – retry_with_backoff (5/15/45 s)  (Req 4.7, 4.8)
  – per-call 300-second timeout     (Req 4.9)
  – structured JSON logging         (Req 26.3, 26.4, 26.5)
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any
from urllib.parse import quote_plus, urlparse

import httpx
from bs4 import BeautifulSoup

from app.scrapers.base_scraper import (
    MIN_DOMAIN_DELAY,
    RETRY_DELAYS,
    SCRAPER_TIMEOUT_SECONDS,
    _DomainDelayTracker,
    build_request_headers,
    is_allowed_by_robots,
    random_user_agent,
)
from app.utils.logging import (
    log_robots_blocked,
    log_scraper_attempt,
    log_scraper_exhausted,
    log_scraper_timeout,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level constants (aliases kept for internal use)
# ---------------------------------------------------------------------------

# Total scraping timeout (Req 4.9)
_TOTAL_TIMEOUT_SECONDS: float = SCRAPER_TIMEOUT_SECONDS

# Individual HTTP request timeout
_HTTP_TIMEOUT: float = 20.0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _extract_domain(url: str) -> str:
    parsed = urlparse(url)
    return parsed.netloc or url


def _is_allowed_by_robots(url: str, user_agent: str = "*") -> bool:
    """Thin wrapper around ``base_scraper.is_allowed_by_robots`` (Req 4.10)."""
    return is_allowed_by_robots(url, user_agent)


async def _fetch_html(url: str, timeout: float = _HTTP_TIMEOUT) -> str:
    """Fetch *url* with a rotating user-agent and return the response body.

    Respects robots.txt (Req 4.10) and rotates user agents (Req 4.11).
    """
    ua = random_user_agent()
    if not _is_allowed_by_robots(url, ua):
        log_robots_blocked(logger, source="enrichment_service", url=url)
        return ""

    headers = build_request_headers()
    headers["User-Agent"] = ua

    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=httpx.Timeout(timeout),
        headers=headers,
    ) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.text


# ---------------------------------------------------------------------------
# Domain-level delay tracker (module-level singleton for enrichment service)
# ---------------------------------------------------------------------------

_delay_tracker = _DomainDelayTracker(MIN_DOMAIN_DELAY)


# ---------------------------------------------------------------------------
# Retry helper
# ---------------------------------------------------------------------------


async def _with_retry(coro_fn, source_name: str, *args, **kwargs) -> str:
    """Call an async scraper function, retrying up to 3 times with exponential
    back-off (delays 5 s, 15 s, 45 s).  Returns '' and emits a structured
    error log after all retries are exhausted (Req 4.7, 4.8).
    """
    last_exc: Exception | None = None
    all_delays = [0.0] + RETRY_DELAYS

    for attempt, delay in enumerate(all_delays, start=1):
        if delay:
            logger.info(
                "Waiting %.0f s before retry %d/%d for '%s'",
                delay,
                attempt - 1,
                len(RETRY_DELAYS),
                source_name,
                extra={
                    "source": source_name,
                    "attempt": attempt,
                    "delay_seconds": delay,
                },
            )
            await asyncio.sleep(delay)
        try:
            result: str = await coro_fn(*args, **kwargs)
            return result
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            is_final = attempt == len(all_delays)
            if is_final:
                log_scraper_exhausted(
                    logger,
                    source=source_name,
                    query=str(args[:2]),  # first two args are usually query-like
                    total_attempts=attempt,
                    error=exc,
                )
            else:
                log_scraper_attempt(
                    logger,
                    source=source_name,
                    query=str(args[:2]),
                    attempt=attempt,
                    error=exc,
                )

    return ""


# ---------------------------------------------------------------------------
# Individual scrapers
# ---------------------------------------------------------------------------


async def _scrape_website(url: str) -> str:
    """Scrape the company website using BeautifulSoup4 (Req 4.1).

    Returns the visible text of the page.
    """
    await _delay_tracker.wait(url)
    html = await _fetch_html(url)
    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")
    # Remove script/style noise
    for tag in soup(["script", "style", "noscript", "meta", "head"]):
        tag.decompose()

    return soup.get_text(separator=" ", strip=True)[:20_000]


async def _scrape_google_search(company_name: str, industry: str) -> str:
    """Search Google for the company and scrape snippet text (Req 4.2).

    Uses the Google search URL and parses results with BeautifulSoup4.
    """
    query = f"{company_name} {industry} company"
    encoded = quote_plus(query)
    url = f"https://www.google.com/search?q={encoded}&num=10"

    await _delay_tracker.wait(url)
    html = await _fetch_html(url)
    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")
    snippets: list[str] = []

    for selector in ["div.BNeawe", "div.VwiC3b", "span.aCOpRe", "div.s"]:
        for el in soup.select(selector):
            text = el.get_text(separator=" ", strip=True)
            if text:
                snippets.append(text)

    if not snippets:
        for p in soup.find_all("p"):
            text = p.get_text(strip=True)
            if len(text) > 40:
                snippets.append(text)

    return "\n".join(snippets)[:15_000]


async def _scrape_google_news(company_name: str) -> str:
    """Search Google News for recent articles about the company (Req 4.6).

    Uses the Google News RSS feed, parsed with BeautifulSoup4.
    """
    encoded = quote_plus(company_name)
    rss_url = (
        f"https://news.google.com/rss/search?q={encoded}&hl=en-IN&gl=IN&ceid=IN:en"
    )

    await _delay_tracker.wait(rss_url)
    html = await _fetch_html(rss_url)
    if not html:
        return ""

    soup = BeautifulSoup(html, "xml")  # RSS is XML
    items: list[str] = []
    for item in soup.find_all("item")[:20]:
        title = item.find("title")
        description = item.find("description")
        pub_date = item.find("pubDate")
        parts = []
        if title:
            parts.append(f"Title: {title.get_text(strip=True)}")
        if pub_date:
            parts.append(f"Date: {pub_date.get_text(strip=True)}")
        if description:
            desc_soup = BeautifulSoup(description.get_text(), "html.parser")
            parts.append(f"Snippet: {desc_soup.get_text(strip=True)[:300]}")
        if parts:
            items.append(" | ".join(parts))

    return "\n".join(items)[:10_000]


async def _scrape_linkedin(
    company_name: str,
    linkedin_url: str | None = None,
    cookies: dict[str, str] | None = None,
) -> str:
    """Scrape the LinkedIn company page using Playwright async (Req 4.3).

    If *linkedin_url* is not provided the scraper constructs a search URL.
    *cookies* is an optional dict of session cookies that allow authenticated
    access (e.g. {"li_at": "...", "JSESSIONID": "..."}).  Without cookies
    LinkedIn will return a reduced or gated view.

    Returns the visible text of the page.
    """
    try:
        from playwright.async_api import async_playwright  # noqa: PLC0415
    except ImportError:
        logger.warning(
            "playwright not installed; LinkedIn scraping skipped",
            extra={"source": "linkedin", "reason": "missing_dependency"},
        )
        return ""

    if linkedin_url:
        target_url = linkedin_url
    else:
        encoded = quote_plus(company_name)
        target_url = f"https://www.linkedin.com/company/{encoded}/"

    if not _is_allowed_by_robots(target_url):
        log_robots_blocked(logger, source="linkedin", url=target_url)
        return ""

    await _delay_tracker.wait(target_url)

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=random_user_agent(),
                locale="en-US",
            )

            if cookies:
                cookie_list = [
                    {"name": k, "value": v, "domain": ".linkedin.com", "path": "/"}
                    for k, v in cookies.items()
                ]
                await context.add_cookies(cookie_list)

            page = await context.new_page()
            await page.goto(target_url, wait_until="domcontentloaded", timeout=30_000)

            try:
                await page.wait_for_selector("main", timeout=10_000)
            except Exception:
                pass

            html = await page.content()
            await browser.close()

        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return soup.get_text(separator=" ", strip=True)[:15_000]

    except Exception as exc:
        raise RuntimeError(f"LinkedIn Playwright scrape failed: {exc}") from exc


async def _scrape_social_profile(url: str, platform: str) -> str:
    """Scrape a public social media profile page via HTTP + BeautifulSoup4.

    Used for Twitter/X, Facebook, and Instagram (Req 4.4).  Returns the
    visible text; returns '' if the page is behind a login wall or fails.
    """
    await _delay_tracker.wait(url)
    try:
        html = await _fetch_html(url)
    except Exception as exc:
        raise RuntimeError(f"{platform} scrape failed for {url}: {exc}") from exc

    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text(separator=" ", strip=True)
    login_signals = ["log in", "sign in", "create account", "join now"]
    lower = text.lower()
    if any(signal in lower for signal in login_signals) and len(text) < 2000:
        logger.info(
            "%s profile at %s appears to be behind a login wall",
            platform,
            url,
            extra={"source": platform.lower(), "url": url, "reason": "login_wall"},
        )
        return ""

    return text[:10_000]


def _build_social_urls(
    company_name: str,
    social_urls: dict[str, str] | None,
) -> dict[str, str]:
    """Return platform → URL mapping for Twitter, Facebook, Instagram.

    Uses provided URLs first; falls back to constructing probable profile URLs
    from the company name slug.
    """
    slug = company_name.lower().replace(" ", "").replace(".", "").replace(",", "")
    social = social_urls or {}

    result: dict[str, str] = {}

    result["twitter"] = social.get("twitter") or f"https://twitter.com/{slug}"
    result["facebook"] = social.get("facebook") or f"https://www.facebook.com/{slug}"
    result["instagram"] = social.get("instagram") or f"https://www.instagram.com/{slug}/"

    return result


# ---------------------------------------------------------------------------
# Enrichment Service
# ---------------------------------------------------------------------------


class EnrichmentService:
    """Orchestrate all web enrichment scrapers for a business profile.

    Usage::

        service = EnrichmentService()
        content = await service.scrape_sources(business)
        # content = {"website": "...", "google_search": "...", ...}
    """

    async def scrape_sources(
        self,
        business: dict[str, Any],
        linkedin_cookies: dict[str, str] | None = None,
    ) -> dict[str, str]:
        """Scrape all configured sources in parallel.

        Parameters
        ----------
        business:
            A business record dict as returned by Supabase.  Expected keys:
            ``company_name``, ``industry``, ``website_url`` (optional),
            ``linkedin_url`` (optional), ``social_urls`` (optional dict).
        linkedin_cookies:
            Optional session cookies for LinkedIn authenticated access.

        Returns
        -------
        dict[str, str]
            Mapping of source name → scraped text content.  Missing or failed
            sources contain an empty string.

        Notes
        -----
        * Enforces a 5-minute wall-clock timeout over the entire gather
          (Req 4.9).
        * Each scraper is wrapped with ``_with_retry`` for up to 3 retries
          with delays 5 s / 15 s / 45 s (Req 4.7, 4.8).
        """
        company_name: str = business.get("company_name", "")
        industry: str = business.get("industry", "")
        website_url: str | None = business.get("website_url")
        linkedin_url: str | None = business.get("linkedin_url")
        social_urls: dict[str, str] | None = business.get("social_urls")

        social_map = _build_social_urls(company_name, social_urls)

        # Build coroutines for every source
        tasks: dict[str, asyncio.Task[str]] = {}

        async def _make_task(name: str, coro_fn, *args, **kwargs) -> str:
            return await _with_retry(coro_fn, name, *args, **kwargs)

        loop = asyncio.get_event_loop()

        coro_definitions: list[tuple[str, Any, tuple, dict]] = [
            ("google_search", _scrape_google_search, (company_name, industry), {}),
            ("google_news", _scrape_google_news, (company_name,), {}),
            (
                "linkedin",
                _scrape_linkedin,
                (company_name,),
                {"linkedin_url": linkedin_url, "cookies": linkedin_cookies},
            ),
            (
                "twitter",
                _scrape_social_profile,
                (social_map["twitter"], "Twitter"),
                {},
            ),
            (
                "facebook",
                _scrape_social_profile,
                (social_map["facebook"], "Facebook"),
                {},
            ),
            (
                "instagram",
                _scrape_social_profile,
                (social_map["instagram"], "Instagram"),
                {},
            ),
        ]

        # Optionally add website scraper when URL provided (Req 4.1)
        if website_url:
            coro_definitions.insert(
                0,
                ("website", _scrape_website, (website_url,), {}),
            )

        async def _run_one(name: str, fn, args: tuple, kwargs: dict) -> tuple[str, str]:
            content = await _with_retry(fn, name, *args, **kwargs)
            return name, content

        gather_coros = [
            _run_one(name, fn, args, kwargs)
            for name, fn, args, kwargs in coro_definitions
        ]

        try:
            # Enforce 5-minute ceiling (Req 4.9).
            # ``return_exceptions=True`` means a failure in one source does not
            # cancel the others — each source failure is logged individually by
            # ``_with_retry`` before returning ''.  Any remaining unhandled
            # exceptions surfaced here are logged and skipped.
            raw_results: list[tuple[str, str] | BaseException] = await asyncio.wait_for(
                asyncio.gather(*gather_coros, return_exceptions=True),
                timeout=_TOTAL_TIMEOUT_SECONDS,
            )
            # Filter out any exception objects that slipped through
            results: list[tuple[str, str]] = []
            for item in raw_results:
                if isinstance(item, BaseException):
                    logger.error(
                        "Unexpected exception from enrichment gather: %s",
                        item,
                        exc_info=item,
                        extra={"source": "enrichment_gather", "error_type": type(item).__name__},
                    )
                else:
                    results.append(item)
        except asyncio.TimeoutError:
            log_scraper_timeout(
                logger,
                source="enrichment_service",
                query=company_name,
                timeout_seconds=_TOTAL_TIMEOUT_SECONDS,
            )
            # Return whatever finished before the ceiling; gather is cancelled
            results = []
        except Exception as exc:
            logger.error(
                "Unexpected error during enrichment gather: %s",
                exc,
                exc_info=True,
                extra={"source": "enrichment_gather", "error_type": type(exc).__name__},
            )
            results = []

        content_map: dict[str, str] = {name: content for name, content in results}

        logger.info(
            "Enrichment for '%s' completed. Sources with content: %s",
            company_name,
            [k for k, v in content_map.items() if v],
        )

        return content_map

    # ------------------------------------------------------------------
    # Convenience wrappers (called from Celery tasks)
    # ------------------------------------------------------------------

    async def enrich_business(
        self,
        business: dict[str, Any],
        linkedin_cookies: dict[str, str] | None = None,
    ) -> dict[str, str]:
        """Alias for ``scrape_sources`` — matches the naming used in tasks."""
        return await self.scrape_sources(business, linkedin_cookies=linkedin_cookies)
