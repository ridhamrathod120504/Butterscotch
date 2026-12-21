"""Sliding-window rate limiter backed by Redis.

Requirements:
- 27.1  Each user is limited to 100 API requests per minute.
- 27.2  Each workspace is limited to 1,000 API requests per minute.
- 27.3  When a limit is exceeded the response is HTTP 429 with a
         ``Retry-After`` header.
- 27.4  Redis is used to track request counts.
- 27.5  Counters are reset using a sliding window algorithm (not fixed buckets).

Design
------
We use a Redis sorted-set per *identity* (user or workspace).  Each request
adds the current timestamp (seconds, float) as both the score **and** the
member value (member = "<timestamp>:<random-nonce>" so duplicates within the
same millisecond are distinct).  Before counting we prune all entries older
than the window length, giving a true sliding window.

Key schema:
    ratelimit:user:<user_id>       – per-user window
    ratelimit:workspace:<ws_id>    – per-workspace window

Each key expires automatically after the window duration so Redis does not
accumulate stale keys.
"""

from __future__ import annotations

import logging
import math
import time
import uuid
from dataclasses import dataclass
from typing import Optional

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from redis import Redis, RedisError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.db.redis import get_redis_client
from app.services.auth_service import decode_access_token

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants (Requirements 27.1, 27.2, 27.5)
# ---------------------------------------------------------------------------

USER_RATE_LIMIT: int = 100          # requests per window
WORKSPACE_RATE_LIMIT: int = 1_000   # requests per window
WINDOW_SECONDS: int = 60            # sliding window size

# Paths that are exempt from rate limiting (health checks, auth endpoints).
_EXEMPT_PATH_PREFIXES: tuple[str, ...] = (
    "/health",
    "/api/v1/auth/login",
    "/api/v1/auth/signup",
    "/api/v1/auth/forgot-password",
    "/api/docs",
    "/api/redoc",
    "/openapi.json",
    "/",
)


# ---------------------------------------------------------------------------
# Core sliding-window logic
# ---------------------------------------------------------------------------


@dataclass
class RateLimitResult:
    allowed: bool
    current_count: int
    limit: int
    retry_after: int  # seconds until oldest entry falls out of the window


def _sliding_window_check(
    redis_client: Redis,
    key: str,
    limit: int,
    window: int = WINDOW_SECONDS,
) -> RateLimitResult:
    """Execute a sliding-window check against *key*.

    Returns a :class:`RateLimitResult` describing whether the request is
    allowed and, if not, how many seconds to wait before retrying.
    """
    now = time.time()
    window_start = now - window
    # Unique member prevents collisions within the same millisecond
    member = f"{now}:{uuid.uuid4().hex[:8]}"

    try:
        pipe = redis_client.pipeline(transaction=True)
        # Remove entries outside the current window
        pipe.zremrangebyscore(key, "-inf", window_start)
        # Count entries inside the window (after removal)
        pipe.zcard(key)
        # Add this request unconditionally; we may remove it if over limit
        pipe.zadd(key, {member: now})
        # Ensure the key expires so stale keys don't accumulate
        pipe.expire(key, window)
        results = pipe.execute()

        # results = [zremrangebyscore_count, zcard_before_add, zadd_result, expire_result]
        count_before = int(results[1])

        if count_before >= limit:
            # Over limit — remove the member we just added (don't count it)
            redis_client.zrem(key, member)
            # Calculate retry_after: seconds until the oldest entry in the
            # window falls outside it.
            oldest_scores = redis_client.zrange(key, 0, 0, withscores=True)
            if oldest_scores:
                oldest_ts = oldest_scores[0][1]
                retry_after = math.ceil(window - (now - oldest_ts))
                retry_after = max(retry_after, 1)
            else:
                retry_after = 1

            return RateLimitResult(
                allowed=False,
                current_count=count_before,
                limit=limit,
                retry_after=retry_after,
            )

        return RateLimitResult(
            allowed=True,
            current_count=count_before + 1,
            limit=limit,
            retry_after=0,
        )

    except RedisError as exc:
        # Fail open: if Redis is unavailable we let the request through rather
        # than blocking all traffic.
        logger.warning("Redis rate-limit check failed (%s) — failing open", exc)
        return RateLimitResult(
            allowed=True,
            current_count=0,
            limit=limit,
            retry_after=0,
        )


# ---------------------------------------------------------------------------
# Public helper: check a single identity
# ---------------------------------------------------------------------------


def check_rate_limit(
    identity: str,
    kind: str,
    limit: int,
    redis_client: Optional[Redis] = None,
) -> RateLimitResult:
    """Check the rate limit for a single identity.

    Args:
        identity: The user_id or workspace_id string.
        kind:     ``"user"`` or ``"workspace"`` — used to namespace the key.
        limit:    Maximum allowed requests per window.
        redis_client: Injected client; uses the singleton if not provided.

    Returns:
        :class:`RateLimitResult`
    """
    client = redis_client or get_redis_client()
    key = f"ratelimit:{kind}:{identity}"
    return _sliding_window_check(client, key, limit)


# ---------------------------------------------------------------------------
# FastAPI / Starlette middleware
# ---------------------------------------------------------------------------


class RateLimitMiddleware(BaseHTTPMiddleware):
    """ASGI middleware enforcing per-user and per-workspace rate limits.

    Per-user limit  : ``USER_RATE_LIMIT`` requests / ``WINDOW_SECONDS``
    Per-workspace   : ``WORKSPACE_RATE_LIMIT`` requests / ``WINDOW_SECONDS``

    The middleware reads the workspace identity from the ``X-Workspace-ID``
    request header (populated by the frontend API client).  User identity is
    extracted by decoding the Bearer JWT from the ``Authorization`` header.

    Auth-related and health-check paths are exempt so unauthenticated users
    can still reach the login/signup endpoints.
    """

    def __init__(self, app, redis_client: Optional[Redis] = None) -> None:
        super().__init__(app)
        self._redis = redis_client  # allow injection for tests

    @property
    def redis(self) -> Redis:
        return self._redis or get_redis_client()

    # ------------------------------------------------------------------
    # Middleware entry-point
    # ------------------------------------------------------------------

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        # Exempt certain paths from rate limiting
        for prefix in _EXEMPT_PATH_PREFIXES:
            if path == prefix or path.startswith(prefix + "/"):
                return await call_next(request)

        # Extract identities
        user_id = self._extract_user_id(request)
        workspace_id = request.headers.get("X-Workspace-ID")

        # Apply per-user rate limit (if authenticated)
        if user_id:
            user_result = check_rate_limit(
                identity=user_id,
                kind="user",
                limit=USER_RATE_LIMIT,
                redis_client=self.redis,
            )
            if not user_result.allowed:
                return self._rate_limit_response(
                    retry_after=user_result.retry_after,
                    detail=f"User rate limit exceeded: {USER_RATE_LIMIT} requests per minute.",
                )

        # Apply per-workspace rate limit (if workspace header present)
        if workspace_id:
            ws_result = check_rate_limit(
                identity=workspace_id,
                kind="workspace",
                limit=WORKSPACE_RATE_LIMIT,
                redis_client=self.redis,
            )
            if not ws_result.allowed:
                return self._rate_limit_response(
                    retry_after=ws_result.retry_after,
                    detail=f"Workspace rate limit exceeded: {WORKSPACE_RATE_LIMIT} requests per minute.",
                )

        return await call_next(request)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_user_id(request: Request) -> Optional[str]:
        """Decode the Bearer JWT and return the ``sub`` claim (user_id).

        Returns ``None`` if the header is absent or the token is invalid —
        the downstream auth dependency will handle the rejection.
        """
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return None
        token = auth_header[7:]
        payload = decode_access_token(token)
        if payload is None:
            return None
        return payload.get("sub")

    @staticmethod
    def _rate_limit_response(retry_after: int, detail: str) -> JSONResponse:
        """Return an HTTP 429 response with Retry-After header (Req 27.3)."""
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={
                "error": {
                    "code": "RATE_LIMIT_EXCEEDED",
                    "message": detail,
                    "retry_after": retry_after,
                }
            },
            headers={"Retry-After": str(retry_after)},
        )
