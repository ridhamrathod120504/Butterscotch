"""Structured JSON logging configuration.

Call ``configure_logging()`` once at application startup (e.g. in
``app/main.py``) to replace the default plain-text formatter with a JSON
formatter.  Every logger in the process will then emit JSON-formatted
records that can be ingested by log-aggregation tools such as Loki, Datadog,
or Elasticsearch.

Log record fields
-----------------
Every log record includes at minimum:

  timestamp   – ISO-8601 UTC timestamp
  level       – DEBUG / INFO / WARNING / ERROR / CRITICAL
  logger      – dotted logger name (e.g. "app.scrapers.base_scraper")
  message     – formatted log message
  module      – source file module name
  function    – calling function name
  line        – source line number

Scraper-specific extra fields (Req 4.7, 4.8)
--------------------------------------------
When scraper code calls ``logger.warning(...)`` or ``logger.error(...)``
with an ``extra`` dict, those keys are merged into the JSON object.
Conventional keys used by scraper code:

  source      – scraper/source name  (e.g. "google_maps", "linkedin")
  query       – the search query string
  url         – the target URL being scraped
  attempt     – retry attempt number  (1-based)
  error_type  – exception class name
  exc_info    – stack trace (auto-included when exc_info=True)

Requirements: 26.1, 26.5 (structured JSON logging format)
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import os
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


# ---------------------------------------------------------------------------
# JSON Formatter
# ---------------------------------------------------------------------------


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON objects.

    Extra fields attached via the ``extra`` parameter of any logging call are
    merged into the top-level JSON object.
    """

    # Fields that are part of LogRecord but that we re-map or skip entirely
    _SKIP_ATTRS: frozenset[str] = frozenset(
        {
            "args",
            "created",
            "exc_info",
            "exc_text",
            "filename",
            "funcName",
            "levelname",
            "levelno",
            "lineno",
            "message",
            "module",
            "msecs",
            "msg",
            "name",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "taskName",
            "thread",
            "threadName",
        }
    )

    def format(self, record: logging.LogRecord) -> str:  # type: ignore[override]
        # Build the base object
        output: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Attach process / thread info at DEBUG level to reduce noise in prod
        if record.levelno <= logging.DEBUG:
            output["pid"] = record.process
            output["thread"] = record.threadName

        # Merge any ``extra`` fields supplied by the caller
        for key, value in record.__dict__.items():
            if key not in self._SKIP_ATTRS and not key.startswith("_"):
                output[key] = value

        # Attach exception info as a structured string
        if record.exc_info:
            output["exc_info"] = self.formatException(record.exc_info)
        elif record.exc_text:
            output["exc_info"] = record.exc_text

        # Stack info (Python 3.2+)
        if record.stack_info:
            output["stack_info"] = self.formatStack(record.stack_info)

        try:
            return json.dumps(output, default=str, ensure_ascii=False)
        except (TypeError, ValueError) as e:
            # Fallback: coerce all values to strings and retry
            safe = {k: str(v) for k, v in output.items()}
            safe["_json_serialization_error"] = str(e)
            return json.dumps(safe, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Public configuration helper
# ---------------------------------------------------------------------------


def configure_logging(
    level: int = logging.INFO,
    *,
    force: bool = False,
    log_file: str | None = None,
    backup_count: int = 30,
) -> None:
    """Configure the root logger to emit JSON-formatted records.

    Parameters
    ----------
    level:
        Root log level.  Pass ``logging.DEBUG`` for verbose output.
    force:
        When *True*, replace any existing handlers on the root logger.
        Default is *False* so that test suites that configure their own
        handlers are not interfered with.
    log_file:
        Optional path for daily-rotated JSON logs (30-day retention by default).
        Falls back to the ``LOG_FILE`` environment variable when omitted.
    backup_count:
        Number of daily log files to retain (default 30).
    """
    root = logging.getLogger()

    if root.handlers and not force:
        return  # Already configured; respect existing setup

    # Remove old handlers if force=True
    if force:
        for handler in root.handlers[:]:
            root.removeHandler(handler)

    formatter = JsonFormatter()

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    stream_handler.setLevel(level)
    root.addHandler(stream_handler)

    target_log_file = log_file if log_file is not None else os.getenv("LOG_FILE")
    if target_log_file:
        Path(target_log_file).parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.TimedRotatingFileHandler(
            filename=target_log_file,
            when="midnight",
            interval=1,
            backupCount=backup_count,
            utc=True,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)
        root.addHandler(file_handler)

    root.setLevel(level)

    # Suppress overly verbose third-party loggers in production
    for noisy_logger in (
        "httpx",
        "httpcore",
        "asyncio",
        "urllib3",
        "charset_normalizer",
        "playwright",
    ):
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)


# ---------------------------------------------------------------------------
# Scraper-specific helpers
# ---------------------------------------------------------------------------


def log_scraper_attempt(
    logger: logging.Logger,
    *,
    source: str,
    query: str,
    url: str = "",
    attempt: int,
    error: Exception | None = None,
) -> None:
    """Emit a structured WARNING log for a failed scraper attempt.

    Usage::

        log_scraper_attempt(
            logger,
            source="google_maps",
            query="coffee shop Mumbai",
            url="https://maps.google.com/...",
            attempt=2,
            error=exc,
        )
    """
    extra: dict[str, Any] = {
        "source": source,
        "query": query,
        "attempt": attempt,
    }
    if url:
        extra["url"] = url
    if error is not None:
        extra["error_type"] = type(error).__name__
        extra["error_detail"] = str(error)

    logger.warning(
        "Scraper '%s' attempt %d failed%s",
        source,
        attempt,
        f": {error}" if error else "",
        extra=extra,
        exc_info=error,
    )


def log_scraper_exhausted(
    logger: logging.Logger,
    *,
    source: str,
    query: str,
    url: str = "",
    total_attempts: int,
    error: Exception | None = None,
) -> None:
    """Emit a structured ERROR log when all retries are exhausted.

    Usage::

        log_scraper_exhausted(
            logger,
            source="justdial",
            query="IT services Bangalore",
            total_attempts=4,  # 1 initial + 3 retries
            error=last_exc,
        )
    """
    extra: dict[str, Any] = {
        "source": source,
        "query": query,
        "total_attempts": total_attempts,
    }
    if url:
        extra["url"] = url
    if error is not None:
        extra["error_type"] = type(error).__name__
        extra["error_detail"] = str(error)

    logger.error(
        "Scraper '%s' exhausted all %d attempts%s — continuing with other sources",
        source,
        total_attempts,
        f" (last error: {error})" if error else "",
        extra=extra,
        exc_info=error,
    )


def log_robots_blocked(
    logger: logging.Logger,
    *,
    source: str,
    url: str,
) -> None:
    """Emit a structured WARNING when robots.txt disallows a URL."""
    logger.warning(
        "robots.txt disallows crawl — skipping URL",
        extra={"source": source, "url": url, "reason": "robots_txt_disallow"},
    )


def log_scraper_timeout(
    logger: logging.Logger,
    *,
    source: str,
    query: str,
    timeout_seconds: float,
) -> None:
    """Emit a structured WARNING when a scraper times out."""
    logger.warning(
        "Scraper '%s' timed out after %.0f seconds",
        source,
        timeout_seconds,
        extra={
            "source": source,
            "query": query,
            "timeout_seconds": timeout_seconds,
            "reason": "timeout",
        },
    )


# ---------------------------------------------------------------------------
# API Request & Celery Task Logging (Req 26.1–26.4)
# ---------------------------------------------------------------------------

_api_logger = logging.getLogger("app.api.requests")
_celery_logger = logging.getLogger("app.celery.tasks")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log every API request with endpoint, user_id, status, and response time."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        start = time.perf_counter()
        endpoint = request.url.path
        method = request.method

        try:
            response = await call_next(request)
        except Exception as exc:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            user_id = getattr(request.state, "user_id", None)
            _api_logger.error(
                "Unhandled exception during %s %s",
                method,
                endpoint,
                extra={
                    "method": method,
                    "endpoint": endpoint,
                    "user_id": user_id,
                    "status": 500,
                    "response_time_ms": duration_ms,
                    "error_type": type(exc).__name__,
                },
                exc_info=True,
            )
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        user_id = getattr(request.state, "user_id", None)
        _api_logger.info(
            "%s %s -> %d (%.2fms)",
            method,
            endpoint,
            response.status_code,
            duration_ms,
            extra={
                "method": method,
                "endpoint": endpoint,
                "user_id": user_id,
                "status": response.status_code,
                "response_time_ms": duration_ms,
            },
        )
        return response


def log_celery_task(
    *,
    task_id: str,
    task_name: str,
    status: str,
    duration_ms: float | None = None,
    error: Exception | None = None,
) -> None:
    """Emit a structured log record for a Celery task lifecycle event (Req 26.2)."""
    extra: dict[str, Any] = {
        "task_id": task_id,
        "task_name": task_name,
        "status": status,
    }
    if duration_ms is not None:
        extra["duration_ms"] = round(duration_ms, 2)
    if error is not None:
        extra["error_type"] = type(error).__name__
        _celery_logger.error(
            "Celery task %s (%s) %s: %s",
            task_name,
            task_id,
            status,
            error,
            extra=extra,
            exc_info=error,
        )
        return

    _celery_logger.info(
        "Celery task %s (%s) %s",
        task_name,
        task_id,
        status,
        extra=extra,
    )
