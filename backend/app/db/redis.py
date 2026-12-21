"""Redis client singleton for rate limiting, caching, and job progress tracking."""

import logging
from typing import Optional

import redis
from redis import Redis

from app.config import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """Singleton Redis connection.

    Uses a single connection pool shared across the process.  Call
    ``get_client()`` to obtain the shared :class:`redis.Redis` instance.
    """

    _instance: Optional[Redis] = None

    @classmethod
    def get_client(cls) -> Redis:
        """Return the shared Redis client, creating it on first call."""
        if cls._instance is None:
            cls._instance = redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            logger.info("Redis client initialized (url=%s)", settings.REDIS_URL)
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Close and discard the shared client (useful in tests)."""
        if cls._instance is not None:
            try:
                cls._instance.close()
            except Exception:
                pass
            cls._instance = None


def get_redis_client() -> Redis:
    """Convenience function: return the shared Redis client."""
    return RedisClient.get_client()
