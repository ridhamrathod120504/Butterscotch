"""Monitoring and alerting helpers (Sentry + Slack webhooks).

Requirements covered: 26.1–26.7
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


def init_sentry(dsn: Optional[str] = None, environment: Optional[str] = None) -> bool:
    """Initialize Sentry SDK if a DSN is configured and ``sentry_sdk`` is installed.

    Returns True when Sentry was initialized, False otherwise.
    """
    target_dsn = (dsn if dsn is not None else settings.SENTRY_DSN).strip()
    if not target_dsn:
        return False

    try:
        import sentry_sdk  # type: ignore[import-not-found]
    except ImportError:
        logger.warning("SENTRY_DSN is set but sentry-sdk is not installed.")
        return False

    integrations: list[Any] = []
    try:
        from sentry_sdk.integrations.fastapi import FastApiIntegration  # type: ignore[import-not-found]
        integrations.append(FastApiIntegration())
    except ImportError:
        pass
    try:
        from sentry_sdk.integrations.celery import CeleryIntegration  # type: ignore[import-not-found]
        integrations.append(CeleryIntegration())
    except ImportError:
        pass

    sentry_sdk.init(
        dsn=target_dsn,
        environment=environment or settings.ENVIRONMENT,
        traces_sample_rate=0.1,
        integrations=integrations,
    )
    logger.info("Sentry monitoring initialized (env=%s)", environment or settings.ENVIRONMENT)
    return True


def send_slack_alert(
    message: str,
    *,
    level: str = "critical",
    webhook_url: Optional[str] = None,
    timeout_seconds: float = 5.0,
) -> bool:
    """Post a critical alert to a Slack incoming webhook if configured.

    Never raises on network/HTTP failures so alerting never crashes callers.
    """
    target_url = (
        webhook_url if webhook_url is not None else settings.SLACK_WEBHOOK_URL
    ).strip()
    if not target_url:
        return False

    payload = {
        "text": f"[{level.upper()}] {message}",
    }
    try:
        response = httpx.post(target_url, json=payload, timeout=timeout_seconds)
        response.raise_for_status()
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to send Slack alert: %s", exc)
        return False
