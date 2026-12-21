"""Abstract base class for all web scrapers.

Every concrete scraper (GoogleMapsScraper, JustDialScraper, etc.) extends
``BaseScraper`` and gets for free:

* User-agent rotation via ``UserAgentRotator`` (Req 11.5)
* Per-source rate limiting via ``RateLimiter`` — max 10 req/min (Req 11.4)
* Human-like random delays of 1-3 s between actions (Req 11.6)
* Domain-level delay enforcement — min 2 s between requests (Req 4.10)
* robots.txt compliance check (Req 4.10)
* ``retry_with_backoff()`` — 3 retries at 5 s / 15 s / 45 s (Req 4.7, 4.8)
* ``with_timeout()`` — per-call 300-second ceiling (Req 4.9)
* ``normalize_lead()`` — converts raw dicts to common ``RawLead`` shape
* Structured JSON logging for every failure event (Req 26.3, 26.4, 26.5)

Minimal contract required from subclasses
------------------------------------------
Implement ``search(query)`` which returns a list of ``RawLead`` objects.
Optionally override ``normalize_lead(raw)`` to convert scraper-specific
field names to the common ``RawLead`` shape.

Usage::

    class MySourceScraper(BaseScraper):
        async def search(self, query: SearchQuery) -> list[RawLead]:
            html = await self.fetch_html("https://example.com/search?q=...")
            raw_items = self._parse(html)
            return [self.normalize_lead(item) for item in raw_items]

Requirements: 4.7, 4.8, 4.9, 4.10, 4.11, 11.4, 11.5, 11.6
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
import urllib.robotparser
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field

from app.utils.logging import (
    log_robots_blocked,
    log_scraper_attempt,
    log_scraper_exhausted,
    log_scraper_timeout,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Realistic desktop/mobile browser user-agent strings (Req 11.5)
_USER_AGENTS: list[str] = [
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/123.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) "
        "Gecko/20100101 Firefox/125.0"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/17.4 Safari/605.1.15"
    ),
    (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0"
    ),
    (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/17.4 Mobile/15E148 Safari/604.1"
    ),
    (
        "Mozilla/5.0 (Linux; Android 14; Pixel 8) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.6367.82 Mobile Safari/537.36"
    ),
    (
        "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:124.0) "
        "Gecko/20100101 Firefox/124.0"
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36 OPR/106.0.0.0"
    ),
]

# Exponential back-off delays between retries (Req 4.7)
RETRY_DELAYS: list[float] = [5.0, 15.0, 45.0]

# Minimum delay between requests to the same domain (Req 4.10)
MIN_DOMAIN_DELAY: float = 2.0

# Per-scraper call timeout (Req 4.9)
SCRAPER_TIMEOUT_SECONDS: float = 300.0

# Individual HTTP request timeout
HTTP_REQUEST_TIMEOUT: float = 30.0

# Rate limit: max requests per source per window (Req 11.4)
RATE_LIMIT_MAX_REQUESTS: int = 10
RATE_LIMIT_WINDOW_SECONDS: int = 60

# Human-like delay range between scraping actions (Req 11.6)
HUMAN_DELAY_MIN: float = 1.0
HUMAN_DELAY_MAX: float = 3.0


# ---------------------------------------------------------------------------
# RawLead — common lead data model
# ---------------------------------------------------------------------------


class RawLead(BaseModel):
    """Normalised lead record produced by any scraper.

    All fields except ``company_name`` and ``source`` are optional because
    different data sources expose different data. Downstream validation and
    scoring will handle missing fields.
    """

    company_name: str
    contact_person: str | None = None
    email: str | None = None
    phone: str | None = None
    website: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str = "India"
    industry: str | None = None
    source: str = ""
    source_url: str | None = None
    rating: float | None = None
    review_count: int | None = None
    # Catch-all for source-specific fields that don't map to the above
    extra_data: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# SearchQuery
# ---------------------------------------------------------------------------


@dataclass
class SearchQuery:
    """Parameters passed to ``BaseScraper.search()``."""

    keywords: str
    location: str = ""
    limit: int = 50
    extra: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# ScraperConfig
# ---------------------------------------------------------------------------


@dataclass
class ScraperConfig:
    """Per-scraper configuration.

    ``source_name`` is used in log output and as the key for the per-source
    ``RateLimiter``.
    """

    source_name: str = "unknown"
    max_retries: int = len(RETRY_DELAYS)   # 3
    timeout_seconds: float = SCRAPER_TIMEOUT_SECONDS
    min_domain_delay: float = MIN_DOMAIN_DELAY
    http_timeout: float = HTTP_REQUEST_TIMEOUT
    respect_robots: bool = True
    rate_limit_max_requests: int = RATE_LIMIT_MAX_REQUESTS
    rate_limit_window_seconds: int = RATE_LIMIT_WINDOW_SECONDS


# ---------------------------------------------------------------------------
# RateLimiter — sliding window (Req 11.4)
# ---------------------------------------------------------------------------


class RateLimiter:
    """Sliding-window rate limiter for a single data source.

    Tracks request timestamps in a deque.  Before each request, stale
    timestamps (older than ``window_seconds``) are evicted.  If the number
    of remaining timestamps equals ``max_requests`` the caller must wait
    until the oldest entry falls outside the window.

    Parameters
    ----------
    max_requests:
        Maximum number of requests allowed within ``window_seconds``.
        Defaults to 10 (Req 11.4).
    window_seconds:
        Length of the sliding window in seconds.  Defaults to 60.

    Usage::

        limiter = RateLimiter(max_requests=10, window=60)
        await limiter.acquire()   # waits if limit is reached
        # … make HTTP request …
    """

    def __init__(
        self,
        max_requests: int = RATE_LIMIT_MAX_REQUESTS,
        window: int = RATE_LIMIT_WINDOW_SECONDS,
    ) -> None:
        self.max_requests = max_requests
        self.window = window
        # deque of monotonic timestamps for each past request
        self._timestamps: deque[float] = deque()

    def _evict_stale(self, now: float) -> None:
        """Remove timestamps older than the window."""
        cutoff = now - self.window
        while self._timestamps and self._timestamps[0] <= cutoff:
            self._timestamps.popleft()

    async def acquire(self) -> None:
        """Block until a request slot is available, then claim it.

        This is an async-friendly busy-wait that sleeps in short increments
        rather than spinning, so it yields control to the event loop.
        """
        while True:
            now = time.monotonic()
            self._evict_stale(now)
            if len(self._timestamps) < self.max_requests:
                self._timestamps.append(now)
                return
            # Oldest request will expire in `wait_seconds`
            oldest = self._timestamps[0]
            wait_seconds = self.window - (now - oldest) + 0.01  # small buffer
            await asyncio.sleep(max(0.0, wait_seconds))

    @property
    def current_count(self) -> int:
        """Number of requests in the current window (for diagnostics)."""
        self._evict_stale(time.monotonic())
        return len(self._timestamps)


# ---------------------------------------------------------------------------
# UserAgentRotator (Req 11.5)
# ---------------------------------------------------------------------------


class UserAgentRotator:
    """Randomly selects a user-agent string from a curated list.

    The list contains a mix of desktop and mobile browser strings to mimic
    realistic browser traffic patterns (Req 11.5).

    Usage::

        rotator = UserAgentRotator()
        ua = rotator.get()   # returns a random UA string each time
    """

    def __init__(self, agents: list[str] | None = None) -> None:
        self._agents: list[str] = agents if agents else list(_USER_AGENTS)
        if not self._agents:
            raise ValueError("UserAgentRotator requires at least one agent string.")

    def get(self) -> str:
        """Return a randomly chosen user-agent string."""
        return random.choice(self._agents)

    def __len__(self) -> int:
        return len(self._agents)


def random_user_agent() -> str:
    """Return a randomly chosen user-agent string."""
    return random.choice(_USER_AGENTS)


# ---------------------------------------------------------------------------
# Domain-level delay tracker
# ---------------------------------------------------------------------------


class _DomainDelayTracker:
    """Enforce a minimum wait between successive requests to the same domain."""

    def __init__(self, min_delay: float = MIN_DOMAIN_DELAY) -> None:
        self._last_hit: dict[str, float] = {}
        self._min_delay = min_delay

    async def wait(self, url: str) -> None:
        domain = _extract_domain(url)
        last = self._last_hit.get(domain, 0.0)
        elapsed = time.monotonic() - last
        remaining = self._min_delay - elapsed
        if remaining > 0:
            await asyncio.sleep(remaining)
        self._last_hit[domain] = time.monotonic()


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------


def _extract_domain(url: str) -> str:
    parsed = urlparse(url)
    return parsed.netloc or url


def build_request_headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Build HTTP headers with a rotated user-agent."""
    headers: dict[str, str] = {
        "User-Agent": UserAgentRotator().get(),
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        ),
        "Accept-Encoding": "gzip, deflate, br",
    }
    if extra:
        headers.update(extra)
    return headers


def is_allowed_by_robots(url: str, user_agent: str = "*") -> bool:
    """Return *True* if robots.txt permits crawling *url* (Req 4.10).

    Fails open (returns *True*) when robots.txt is unreachable or malformed,
    so transient network issues don't silently suppress all scraping.
    """
    try:
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(robots_url)
        rp.read()
        return rp.can_fetch(user_agent, url)
    except Exception as exc:
        logger.debug(
            "robots.txt check failed for %s — failing open: %s",
            url,
            exc,
            extra={"url": url, "reason": "robots_check_error"},
        )
        return True  # fail-open


async def human_delay(
    min_seconds: float = HUMAN_DELAY_MIN,
    max_seconds: float = HUMAN_DELAY_MAX,
) -> None:
    """Sleep for a random duration to mimic human browsing pace (Req 11.6).

    Default range is 1–3 seconds as required. Call this between individual
    scraping actions (page loads, element interactions, etc.).

    Parameters
    ----------
    min_seconds:
        Lower bound of the random sleep range (default 1.0).
    max_seconds:
        Upper bound of the random sleep range (default 3.0).
    """
    delay = random.uniform(min_seconds, max_seconds)
    await asyncio.sleep(delay)


# ---------------------------------------------------------------------------
# Base Scraper
# ---------------------------------------------------------------------------


class BaseScraper(ABC):
    """Abstract base class all concrete scrapers must extend.

    Provides the core error-handling and resilience infrastructure so each
    subclass only needs to implement the source-specific ``search()`` method.

    Attributes
    ----------
    config : ScraperConfig
        Scraper-level settings (retries, timeouts, delays, etc.).
    rate_limiter : RateLimiter
        Sliding-window rate limiter — max 10 req/min per source (Req 11.4).
    user_agents : UserAgentRotator
        User-agent rotator for all HTTP requests (Req 11.5).
    _delay_tracker : _DomainDelayTracker
        Shared per-instance domain delay state.
    """

    def __init__(self, config: ScraperConfig | None = None) -> None:
        self.config: ScraperConfig = config or ScraperConfig()
        self.rate_limiter = RateLimiter(
            max_requests=self.config.rate_limit_max_requests,
            window=self.config.rate_limit_window_seconds,
        )
        self.user_agents = UserAgentRotator()
        self._delay_tracker = _DomainDelayTracker(self.config.min_domain_delay)
        self._logger = logging.getLogger(
            f"{__name__}.{self.config.source_name}"
        )

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @abstractmethod
    async def search(self, query: SearchQuery) -> list[RawLead]:
        """Execute a search and return a list of normalised leads.

        Subclasses implement this method.  They should call
        ``self.fetch_html()`` (or ``self.fetch_json()``) rather than making
        raw HTTP calls so that user-agent rotation, rate limiting, domain
        delays, and robots.txt checks are applied automatically.

        Between discrete scraping actions (e.g. scrolling a page, clicking
        a card) call ``await human_delay()`` to simulate human pace (Req 11.6).
        """

    # ------------------------------------------------------------------
    # Retry with exponential back-off (Req 4.7, 4.8)
    # ------------------------------------------------------------------

    async def retry_with_backoff(
        self,
        coro_fn,
        *args,
        query: str = "",
        url: str = "",
        **kwargs,
    ) -> Any:
        """Call *coro_fn* with *args*/*kwargs*, retrying on failure.

        Retry schedule (Req 4.7):
            Attempt 1: immediate
            Attempt 2: wait 5 s
            Attempt 3: wait 15 s
            Attempt 4: wait 45 s
            → raise on final failure

        On each failure, structured log entries are emitted so errors are
        traceable (Req 4.8, 26.3, 26.4).  When all retries are exhausted
        the exception is re-raised so the caller (or ``with_timeout``) can
        decide how to handle it.

        Parameters
        ----------
        coro_fn:
            An async callable accepting ``*args, **kwargs``.
        *args:
            Positional arguments forwarded to *coro_fn*.
        query:
            Human-readable search query string — appears in log output.
        url:
            Target URL (optional) — appears in log output.
        **kwargs:
            Keyword arguments forwarded to *coro_fn*.

        Returns
        -------
        Any
            The return value of *coro_fn* on success.

        Raises
        ------
        Exception
            The last exception raised by *coro_fn* after all retries fail.
        """
        source = self.config.source_name
        delays = RETRY_DELAYS[: self.config.max_retries]
        # Prepend 0 so attempt 1 runs immediately
        all_delays = [0.0] + delays
        last_exc: Exception | None = None

        for attempt, delay in enumerate(all_delays, start=1):
            if delay:
                self._logger.info(
                    "Waiting %.0f s before retry %d/%d for '%s'",
                    delay,
                    attempt - 1,
                    len(delays),
                    source,
                    extra={"source": source, "attempt": attempt, "delay_seconds": delay},
                )
                await asyncio.sleep(delay)

            try:
                return await coro_fn(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                is_final = attempt == len(all_delays)

                if is_final:
                    log_scraper_exhausted(
                        self._logger,
                        source=source,
                        query=query,
                        url=url,
                        total_attempts=attempt,
                        error=exc,
                    )
                else:
                    log_scraper_attempt(
                        self._logger,
                        source=source,
                        query=query,
                        url=url,
                        attempt=attempt,
                        error=exc,
                    )

        raise last_exc  # type: ignore[misc]

    # ------------------------------------------------------------------
    # Timeout wrapper (Req 4.9)
    # ------------------------------------------------------------------

    async def with_timeout(
        self,
        coro,
        *,
        query: str = "",
    ) -> Any:
        """Execute *coro* within ``config.timeout_seconds``.

        On ``asyncio.TimeoutError`` a structured warning is logged and
        ``None`` is returned so the caller can treat it as an empty result
        rather than a hard failure.

        Parameters
        ----------
        coro:
            Awaitable to execute.
        query:
            Descriptive query string for log context.

        Returns
        -------
        Any
            Result of *coro*, or ``None`` on timeout.
        """
        try:
            return await asyncio.wait_for(
                coro,
                timeout=self.config.timeout_seconds,
            )
        except asyncio.TimeoutError:
            log_scraper_timeout(
                self._logger,
                source=self.config.source_name,
                query=query,
                timeout_seconds=self.config.timeout_seconds,
            )
            return None

    # ------------------------------------------------------------------
    # HTTP helpers (rate limit + robots.txt + UA rotation built in)
    # ------------------------------------------------------------------

    async def fetch_html(
        self,
        url: str,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> str:
        """Fetch *url* and return the response body as text.

        Applies in order:
        1. Rate limit check — waits if 10 req/min window is full (Req 11.4)
        2. robots.txt check (Req 4.10) — returns '' if disallowed
        3. Domain delay enforcement (Req 4.10)
        4. User-agent rotation (Req 11.5)

        Raises ``httpx.HTTPError`` on non-2xx responses or network errors.
        """
        await self.rate_limiter.acquire()
        ua = self.user_agents.get()

        if self.config.respect_robots and not is_allowed_by_robots(url, ua):
            log_robots_blocked(
                self._logger,
                source=self.config.source_name,
                url=url,
            )
            return ""

        # Enforce per-domain delay
        await self._delay_tracker.wait(url)

        headers = build_request_headers(extra_headers)
        headers["User-Agent"] = ua  # ensure this UA was the one checked

        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=httpx.Timeout(self.config.http_timeout),
            headers=headers,
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.text

    async def fetch_json(
        self,
        url: str,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        """Fetch *url* and return the parsed JSON body.

        Applies the same guards as ``fetch_html``.
        Raises ``httpx.HTTPError`` on failure or ``ValueError`` if the
        response body is not valid JSON.
        """
        await self.rate_limiter.acquire()
        ua = self.user_agents.get()

        if self.config.respect_robots and not is_allowed_by_robots(url, ua):
            log_robots_blocked(
                self._logger,
                source=self.config.source_name,
                url=url,
            )
            return None

        await self._delay_tracker.wait(url)

        headers = build_request_headers(extra_headers)
        headers["User-Agent"] = ua
        headers.setdefault("Accept", "application/json")

        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=httpx.Timeout(self.config.http_timeout),
            headers=headers,
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()

    # ------------------------------------------------------------------
    # Lead normalisation
    # ------------------------------------------------------------------

    def normalize_lead(self, raw: dict[str, Any]) -> RawLead:
        """Convert a scraper-specific raw dict to the common ``RawLead`` shape.

        The default implementation passes every key in *raw* directly to the
        ``RawLead`` constructor, ignoring unknown keys.  Subclasses override
        this to remap source-specific field names.

        Parameters
        ----------
        raw:
            Dict produced by the scraper's parsing logic.

        Returns
        -------
        RawLead
            Validated common lead record.
        """
        # Extract only the fields that RawLead knows about; put the rest in extra_data
        known_fields = set(RawLead.model_fields.keys()) - {"extra_data"}
        lead_kwargs: dict[str, Any] = {}
        extra: dict[str, Any] = {}

        for key, value in raw.items():
            if key in known_fields:
                lead_kwargs[key] = value
            else:
                extra[key] = value

        if extra:
            lead_kwargs["extra_data"] = extra

        return RawLead(**lead_kwargs)
