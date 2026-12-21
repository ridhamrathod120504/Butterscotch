"""Web scraping modules."""

from app.scrapers.base_scraper import (
    BaseScraper,
    RawLead,
    RateLimiter,
    ScraperConfig,
    SearchQuery,
    UserAgentRotator,
    human_delay,
)
from app.scrapers.google_maps_scraper import GoogleMapsScraper
from app.scrapers.justdial_scraper import JustDialScraper
from app.scrapers.linkedin_scraper import LinkedInScraper

__all__ = [
    "BaseScraper",
    "GoogleMapsScraper",
    "JustDialScraper",
    "LinkedInScraper",
    "RawLead",
    "RateLimiter",
    "ScraperConfig",
    "SearchQuery",
    "UserAgentRotator",
    "human_delay",
]
