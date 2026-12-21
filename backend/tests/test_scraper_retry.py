"""
Property-based tests for BaseScraper retry_with_backoff behavior.

**Validates: Requirements 4.7**

Requirement 4.7: WHEN a scraper fails, THE Enrichment_Engine SHALL retry up to
3 times with exponential backoff delays of 5, 15, and 45 seconds.

Property 5: Scraper Retry Behavior
    - Attempts exactly 3 retries (4 total calls: 1 initial + 3 retries) when
      all calls fail.
    - Uses delays of exactly 5s, 15s, 45s in that order (before retries 1, 2, 3).
    - Succeeds on the first successful attempt (stops retrying early).
    - Raises the original exception after exhausting all retries.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st


from app.scrapers.base_scraper import BaseScraper, ScraperConfig, RETRY_DELAYS


# ---------------------------------------------------------------------------
# Minimal concrete scraper for testing
# ---------------------------------------------------------------------------


class _StubScraper(BaseScraper):
    """Minimal concrete scraper — search() is never called in retry tests."""

    async def search(self, query):  # pragma: no cover
        return []


def _make_scraper(max_retries: int = 3) -> _StubScraper:
    config = ScraperConfig(source_name="stub", max_retries=max_retries)
    return _StubScraper(config=config)


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Generate a number-of-failures-before-success: 0 means succeeds immediately,
# 1-3 means fails N times then succeeds, 4+ means always fails (>= 4 failures
# with max_retries=3 means all 4 attempts fail).
_failures_before_success = st.integers(min_value=0, max_value=4)

# A small selection of distinct exception types to vary failure scenarios
_exc_classes = st.sampled_from([
    ValueError,
    RuntimeError,
    ConnectionError,
    TimeoutError,
    OSError,
])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _build_failing_then_succeeding_fn(n_failures: int, exc: Exception):
    """
    Return an async callable that raises *exc* for the first *n_failures*
    invocations, then returns "ok".
    """
    call_count = [0]

    async def _fn():
        call_count[0] += 1
        if call_count[0] <= n_failures:
            raise exc
        return "ok"

    return _fn, call_count


# ---------------------------------------------------------------------------
# Property 5a — Total calls when all attempts fail
# ---------------------------------------------------------------------------


@settings(max_examples=100)
@given(exc_class=_exc_classes)
def test_exhausted_retries_make_exactly_four_calls(exc_class):
    """
    Property 5a: When every attempt raises an exception, retry_with_backoff
    makes exactly 4 calls (1 initial + 3 retries) and then re-raises.

    **Validates: Requirements 4.7**
    """
    scraper = _make_scraper(max_retries=3)
    exc = exc_class("simulated failure")
    fn, call_count = _build_failing_then_succeeding_fn(n_failures=4, exc=exc)

    with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        with pytest.raises(exc_class):
            asyncio.get_event_loop().run_until_complete(
                scraper.retry_with_backoff(fn)
            )

    assert call_count[0] == 4, (
        f"Expected 4 total calls (1 initial + 3 retries), got {call_count[0]}"
    )


# ---------------------------------------------------------------------------
# Property 5b — Backoff delays are exactly 5s, 15s, 45s
# ---------------------------------------------------------------------------


@settings(max_examples=100)
@given(exc_class=_exc_classes)
def test_exhausted_retries_use_exact_backoff_delays(exc_class):
    """
    Property 5b: When all attempts fail, asyncio.sleep is called with the
    exact delays [5, 15, 45] before retries 1, 2, and 3 respectively.
    The initial attempt has no preceding sleep call.

    **Validates: Requirements 4.7**
    """
    scraper = _make_scraper(max_retries=3)
    exc = exc_class("simulated failure")
    fn, _ = _build_failing_then_succeeding_fn(n_failures=4, exc=exc)

    with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        with pytest.raises(exc_class):
            asyncio.get_event_loop().run_until_complete(
                scraper.retry_with_backoff(fn)
            )

    sleep_args = [c.args[0] for c in mock_sleep.call_args_list]
    assert sleep_args == RETRY_DELAYS, (
        f"Expected sleep delays {RETRY_DELAYS}, got {sleep_args}"
    )


# ---------------------------------------------------------------------------
# Property 5c — Early success stops retrying
# ---------------------------------------------------------------------------


@settings(max_examples=100)
@given(
    n_failures=st.integers(min_value=0, max_value=3),
    exc_class=_exc_classes,
)
def test_early_success_stops_retrying(n_failures: int, exc_class):
    """
    Property 5c: When the function succeeds on attempt k (after k-1 failures),
    retry_with_backoff returns "ok" and makes exactly k total calls — no further
    calls are made after the first success.

    **Validates: Requirements 4.7**
    """
    scraper = _make_scraper(max_retries=3)
    exc = exc_class("simulated failure")
    fn, call_count = _build_failing_then_succeeding_fn(n_failures=n_failures, exc=exc)

    with patch("asyncio.sleep", new_callable=AsyncMock):
        result = asyncio.get_event_loop().run_until_complete(
            scraper.retry_with_backoff(fn)
        )

    assert result == "ok"
    assert call_count[0] == n_failures + 1, (
        f"Expected {n_failures + 1} total call(s), got {call_count[0]}"
    )


# ---------------------------------------------------------------------------
# Property 5d — Exception identity is preserved
# ---------------------------------------------------------------------------


@settings(max_examples=100)
@given(exc_class=_exc_classes)
def test_original_exception_is_reraised(exc_class):
    """
    Property 5d: After exhausting all retries, retry_with_backoff raises the
    exact exception type produced by the failing function (not a wrapper).

    **Validates: Requirements 4.7**
    """
    scraper = _make_scraper(max_retries=3)
    sentinel_msg = "original error message"
    exc = exc_class(sentinel_msg)
    fn, _ = _build_failing_then_succeeding_fn(n_failures=4, exc=exc)

    with patch("asyncio.sleep", new_callable=AsyncMock):
        with pytest.raises(exc_class) as exc_info:
            asyncio.get_event_loop().run_until_complete(
                scraper.retry_with_backoff(fn)
            )

    assert sentinel_msg in str(exc_info.value), (
        f"Re-raised exception should contain '{sentinel_msg}', "
        f"got: {exc_info.value}"
    )


# ---------------------------------------------------------------------------
# Property 5e — Partial failures: correct sleep count matches failures count
# ---------------------------------------------------------------------------


@settings(max_examples=100)
@given(
    n_failures=st.integers(min_value=1, max_value=3),
    exc_class=_exc_classes,
)
def test_partial_failures_sleep_count_matches_failure_count(
    n_failures: int, exc_class
):
    """
    Property 5e: When the function fails n times (1 ≤ n ≤ 3) before succeeding,
    asyncio.sleep is called exactly n times with the first n values from
    [5, 15, 45].

    **Validates: Requirements 4.7**
    """
    scraper = _make_scraper(max_retries=3)
    exc = exc_class("fail")
    fn, _ = _build_failing_then_succeeding_fn(n_failures=n_failures, exc=exc)

    with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        asyncio.get_event_loop().run_until_complete(
            scraper.retry_with_backoff(fn)
        )

    sleep_args = [c.args[0] for c in mock_sleep.call_args_list]
    expected_delays = RETRY_DELAYS[:n_failures]
    assert sleep_args == expected_delays, (
        f"After {n_failures} failure(s), expected sleep calls {expected_delays}, "
        f"got {sleep_args}"
    )
