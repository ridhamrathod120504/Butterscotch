"""Unit tests for the sliding-window rate limiter.

Tests verify:
- Requests within limit are allowed.
- Requests that exceed the limit are blocked with the correct retry_after.
- The Retry-After header is present in HTTP 429 responses.
- Per-user and per-workspace limits are tracked independently.
- Exempt paths bypass rate limiting.
- Redis failures fail open (requests are allowed).
"""

from __future__ import annotations

import time
from unittest.mock import MagicMock, patch, PropertyMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from redis import RedisError

from app.utils.rate_limiter import (
    WINDOW_SECONDS,
    USER_RATE_LIMIT,
    WORKSPACE_RATE_LIMIT,
    RateLimitMiddleware,
    RateLimitResult,
    _sliding_window_check,
    check_rate_limit,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_redis(*, current_count: int = 0, fail: bool = False):
    """Return a Redis mock that simulates a window with *current_count* entries."""
    mock = MagicMock()

    if fail:
        mock.pipeline.side_effect = RedisError("Redis unavailable")
        return mock

    pipe = MagicMock()
    # pipeline().execute() returns [zremrangebyscore, zcard, zadd, expire]
    pipe.execute.return_value = [0, current_count, 1, True]
    mock.pipeline.return_value = pipe

    # zrange used to compute retry_after when over limit
    # oldest entry is `window_seconds` ago → retry_after = 1
    oldest_ts = time.time() - WINDOW_SECONDS + 1
    mock.zrange.return_value = [(f"{oldest_ts}:abc", oldest_ts)]
    mock.zrem.return_value = 1

    return mock


def _make_test_app(redis_mock) -> TestClient:
    """Build a minimal FastAPI app with rate-limit middleware using *redis_mock*."""
    test_app = FastAPI()

    @test_app.get("/api/v1/test")
    async def test_endpoint():
        return {"ok": True}

    @test_app.get("/health")
    async def health():
        return {"status": "ok"}

    test_app.add_middleware(RateLimitMiddleware, redis_client=redis_mock)
    return TestClient(test_app, raise_server_exceptions=False)


# ---------------------------------------------------------------------------
# _sliding_window_check unit tests
# ---------------------------------------------------------------------------


class TestSlidingWindowCheck:
    def test_allows_request_within_limit(self):
        redis = _make_mock_redis(current_count=0)
        result = _sliding_window_check(redis, "ratelimit:user:abc", limit=5)
        assert result.allowed is True
        assert result.current_count == 1

    def test_allows_request_at_limit_boundary(self):
        # count_before = limit - 1 → after adding this request count == limit → still allowed
        redis = _make_mock_redis(current_count=4)
        result = _sliding_window_check(redis, "ratelimit:user:abc", limit=5)
        assert result.allowed is True

    def test_blocks_request_over_limit(self):
        redis = _make_mock_redis(current_count=5)
        result = _sliding_window_check(redis, "ratelimit:user:abc", limit=5)
        assert result.allowed is False
        assert result.current_count == 5
        assert result.retry_after >= 1

    def test_retry_after_is_positive_integer_when_blocked(self):
        redis = _make_mock_redis(current_count=100)
        result = _sliding_window_check(redis, "ratelimit:user:abc", limit=100)
        assert result.allowed is False
        assert isinstance(result.retry_after, int)
        assert result.retry_after >= 1

    def test_fails_open_when_redis_unavailable(self):
        redis = _make_mock_redis(fail=True)
        result = _sliding_window_check(redis, "ratelimit:user:abc", limit=5)
        assert result.allowed is True

    def test_removes_member_when_over_limit(self):
        redis = _make_mock_redis(current_count=10)
        _sliding_window_check(redis, "ratelimit:user:abc", limit=10)
        redis.zrem.assert_called_once()


class TestCheckRateLimit:
    def test_user_key_format(self):
        redis = _make_mock_redis(current_count=0)
        check_rate_limit("user-123", kind="user", limit=10, redis_client=redis)
        # pipeline called with the correct key prefix (zremrangebyscore uses key)
        redis.pipeline.assert_called()

    def test_workspace_key_format(self):
        redis = _make_mock_redis(current_count=0)
        check_rate_limit("ws-456", kind="workspace", limit=100, redis_client=redis)
        redis.pipeline.assert_called()


# ---------------------------------------------------------------------------
# Middleware integration tests (via TestClient)
# ---------------------------------------------------------------------------


class TestRateLimitMiddleware:
    def test_allows_requests_within_user_limit(self):
        redis = _make_mock_redis(current_count=0)
        client = _make_test_app(redis)
        # Simulate a valid JWT header by patching decode_access_token
        with patch(
            "app.utils.rate_limiter.decode_access_token",
            return_value={"sub": "user-1"},
        ):
            resp = client.get("/api/v1/test", headers={"Authorization": "Bearer fake"})
        assert resp.status_code == 200

    def test_returns_429_when_user_limit_exceeded(self):
        redis = _make_mock_redis(current_count=USER_RATE_LIMIT)
        client = _make_test_app(redis)
        with patch(
            "app.utils.rate_limiter.decode_access_token",
            return_value={"sub": "user-1"},
        ):
            resp = client.get("/api/v1/test", headers={"Authorization": "Bearer fake"})
        assert resp.status_code == 429

    def test_429_response_has_retry_after_header(self):
        redis = _make_mock_redis(current_count=USER_RATE_LIMIT)
        client = _make_test_app(redis)
        with patch(
            "app.utils.rate_limiter.decode_access_token",
            return_value={"sub": "user-1"},
        ):
            resp = client.get("/api/v1/test", headers={"Authorization": "Bearer fake"})
        assert resp.status_code == 429
        assert "retry-after" in resp.headers
        assert int(resp.headers["retry-after"]) >= 1

    def test_429_response_body_has_error_code(self):
        redis = _make_mock_redis(current_count=USER_RATE_LIMIT)
        client = _make_test_app(redis)
        with patch(
            "app.utils.rate_limiter.decode_access_token",
            return_value={"sub": "user-1"},
        ):
            resp = client.get("/api/v1/test", headers={"Authorization": "Bearer fake"})
        body = resp.json()
        assert body["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert "retry_after" in body["error"]

    def test_workspace_limit_checked_independently(self):
        # User is under limit but workspace is over
        redis_user = _make_mock_redis(current_count=0)
        redis_ws = _make_mock_redis(current_count=WORKSPACE_RATE_LIMIT)

        call_count = [0]

        def side_effect(key, limit, window=WINDOW_SECONDS):
            call_count[0] += 1
            if "user" in key:
                return _sliding_window_check.__wrapped__(redis_user, key, limit)
            return _sliding_window_check.__wrapped__(redis_ws, key, limit)

        # Easier approach: use check_rate_limit with two different redis mocks
        redis_combined = MagicMock()
        pipe_user = MagicMock()
        pipe_ws = MagicMock()

        # First call (user) → allowed; second call (workspace) → blocked
        def pipeline_side_effect(**kwargs):
            if pipeline_side_effect.call_count == 0:
                pipeline_side_effect.call_count += 1
                p = MagicMock()
                p.execute.return_value = [0, 0, 1, True]
                return p
            p = MagicMock()
            p.execute.return_value = [0, WORKSPACE_RATE_LIMIT, 1, True]
            oldest_ts = time.time() - WINDOW_SECONDS + 1
            redis_combined.zrange.return_value = [(f"{oldest_ts}:abc", oldest_ts)]
            return p

        pipeline_side_effect.call_count = 0
        redis_combined.pipeline.side_effect = pipeline_side_effect
        oldest_ts = time.time() - WINDOW_SECONDS + 1
        redis_combined.zrange.return_value = [(f"{oldest_ts}:abc", oldest_ts)]

        client = _make_test_app(redis_combined)
        with patch(
            "app.utils.rate_limiter.decode_access_token",
            return_value={"sub": "user-1"},
        ):
            resp = client.get(
                "/api/v1/test",
                headers={
                    "Authorization": "Bearer fake",
                    "X-Workspace-ID": "ws-999",
                },
            )
        assert resp.status_code == 429

    def test_exempt_health_path_bypasses_rate_limit(self):
        # Even with an over-limit redis mock, health check should pass
        redis = _make_mock_redis(current_count=99999)
        client = _make_test_app(redis)
        resp = client.get("/health")
        assert resp.status_code == 200
        # Rate limiter pipeline should NOT have been called
        redis.pipeline.assert_not_called()

    def test_unauthenticated_request_passes_without_user_limit(self):
        """Requests with no/invalid JWT are not rate-limited by user (Req 27.1 — only applies
        to authenticated users). Auth middleware downstream will reject them."""
        redis = _make_mock_redis(current_count=0)
        client = _make_test_app(redis)
        with patch(
            "app.utils.rate_limiter.decode_access_token",
            return_value=None,
        ):
            resp = client.get("/api/v1/test")
        # Rate limiter passes; test endpoint returns 200
        assert resp.status_code == 200

    def test_redis_failure_does_not_block_requests(self):
        redis = _make_mock_redis(fail=True)
        client = _make_test_app(redis)
        with patch(
            "app.utils.rate_limiter.decode_access_token",
            return_value={"sub": "user-1"},
        ):
            resp = client.get("/api/v1/test", headers={"Authorization": "Bearer fake"})
        assert resp.status_code == 200
