"""Property-based tests for Celery background task retry behavior.

Validates: Requirements 19.10

Property 14: Task Retry Behavior
    For any failed background task, the system SHALL retry exactly 2 times
    with exponential backoff before marking the task as permanently failed.
"""

from __future__ import annotations

import sys
from typing import Any
from unittest.mock import MagicMock, patch

from hypothesis import given, settings
from hypothesis import strategies as st

if "tiktoken" not in sys.modules:
    try:
        import tiktoken  # noqa: F401
    except ModuleNotFoundError:
        sys.modules["tiktoken"] = MagicMock()

from app.celery_app import celery_app
from app.tasks.enrichment_tasks import enrich_business
from app.tasks.scraping_tasks import scrape_leads

_TRANSIENT_ERRORS = (ConnectionError, TimeoutError, OSError)

# Shared per-run state for module-level test tasks (avoids re-registering
# identically named Celery tasks inside Hypothesis @given loops).
_RUN_STATE: dict[str, Any] = {}


@celery_app.task(
    bind=True,
    name="tests.test_task_retry_properties._always_fails_task",
    max_retries=2,
    autoretry_for=_TRANSIENT_ERRORS,
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=False,
)
def _always_fails_task(self):
    _RUN_STATE["attempts"] += 1
    raise _RUN_STATE["exc_cls"](_RUN_STATE["error_msg"])


@celery_app.task(
    bind=True,
    name="tests.test_task_retry_properties._recovers_task",
    max_retries=2,
    autoretry_for=_TRANSIENT_ERRORS,
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=False,
)
def _recovers_task(self):
    _RUN_STATE["attempts"] += 1
    if _RUN_STATE["attempts"] <= _RUN_STATE["fail_count"]:
        raise _RUN_STATE["exc_cls"]("transient")
    return {"status": "ok", "attempts": _RUN_STATE["attempts"]}


# ---------------------------------------------------------------------------
# Property 14: Task Retry Behavior
# Validates: Requirements 19.10
# ---------------------------------------------------------------------------


class TestTaskRetryBehaviorProperties:
    """Property 14: Task Retry Behavior — Validates: Requirements 19.10"""

    def test_production_tasks_configure_2_retries_with_exponential_backoff(self):
        """**Validates: Requirements 19.10**

        Verify Celery global config and production tasks (enrich_business,
        scrape_leads) enforce max_retries=2 and exponential backoff.
        """
        assert celery_app.conf.task_max_retries == 2

        for task in (enrich_business, scrape_leads):
            assert task.max_retries == 2
            assert getattr(task, "retry_backoff", False) is True
            for exc_cls in _TRANSIENT_ERRORS:
                assert exc_cls in task.autoretry_for

    @settings(max_examples=50, deadline=None)
    @given(
        exc_cls=st.sampled_from(_TRANSIENT_ERRORS),
        error_msg=st.text(min_size=1, max_size=40),
    )
    def test_always_failing_task_retries_exactly_twice_with_exponential_backoff(
        self,
        exc_cls: type[Exception],
        error_msg: str,
    ) -> None:
        """**Validates: Requirements 19.10**

        Property: for any transient error raised on every attempt, a task with
        max_retries=2 and retry_backoff=True executes 3 times total (1 initial
        + 2 retries), with strictly increasing exponential backoff countdowns,
        before ending in permanent FAILURE.
        """
        _RUN_STATE.clear()
        _RUN_STATE["attempts"] = 0
        _RUN_STATE["exc_cls"] = exc_cls
        _RUN_STATE["error_msg"] = error_msg

        retry_countdowns: list[float] = []
        orig_retry = _always_fails_task.retry

        def _spy_retry(*args, **kwargs):
            # Only record countdowns when a retry will actually be scheduled
            # (when retries < max_retries); on the final failure Celery's
            # autoretry calls retry() which immediately re-raises.
            if (
                _always_fails_task.request.retries < _always_fails_task.max_retries
                and "countdown" in kwargs
                and kwargs["countdown"] is not None
            ):
                retry_countdowns.append(float(kwargs["countdown"]))
            return orig_retry(*args, **kwargs)

        prev_eager = celery_app.conf.task_always_eager
        prev_prop = celery_app.conf.task_eager_propagates
        celery_app.conf.task_always_eager = True
        celery_app.conf.task_eager_propagates = False
        try:
            with (
                patch.object(_always_fails_task, "retry", side_effect=_spy_retry),
                patch("time.sleep"),
            ):
                result = _always_fails_task.apply()
        finally:
            celery_app.conf.task_always_eager = prev_eager
            celery_app.conf.task_eager_propagates = prev_prop

        assert _RUN_STATE["attempts"] == 3, (
            f"Expected 1 initial + 2 retries = 3 attempts, got {_RUN_STATE['attempts']}"
        )
        assert len(retry_countdowns) == 2
        assert retry_countdowns[0] >= 1
        assert retry_countdowns[1] > retry_countdowns[0]
        assert result.state == "FAILURE"

    @settings(max_examples=50, deadline=None)
    @given(
        fail_count=st.integers(min_value=0, max_value=2),
        exc_cls=st.sampled_from(_TRANSIENT_ERRORS),
    )
    def test_task_recovers_within_max_retries_when_transient_error_clears(
        self,
        fail_count: int,
        exc_cls: type[Exception],
    ) -> None:
        """**Validates: Requirements 19.10**

        Property: if a task fails 0..2 times and succeeds on the next attempt,
        it retries exactly fail_count times and finishes in SUCCESS.
        """
        _RUN_STATE.clear()
        _RUN_STATE["attempts"] = 0
        _RUN_STATE["fail_count"] = fail_count
        _RUN_STATE["exc_cls"] = exc_cls

        prev_eager = celery_app.conf.task_always_eager
        prev_prop = celery_app.conf.task_eager_propagates
        celery_app.conf.task_always_eager = True
        celery_app.conf.task_eager_propagates = False
        try:
            with patch("time.sleep"):
                result = _recovers_task.apply()
        finally:
            celery_app.conf.task_always_eager = prev_eager
            celery_app.conf.task_eager_propagates = prev_prop

        assert result.state == "SUCCESS"
        assert _RUN_STATE["attempts"] == fail_count + 1
