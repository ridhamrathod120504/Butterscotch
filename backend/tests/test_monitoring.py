"""Unit tests for Sentry initialization and Slack critical alerting."""

from __future__ import annotations

import sys
from types import ModuleType
from unittest.mock import MagicMock, patch

from app.utils.monitoring import init_sentry, send_slack_alert


class TestMonitoring:
    def test_init_sentry_returns_false_when_dsn_empty(self):
        assert init_sentry(dsn="") is False

    def test_init_sentry_calls_sdk_when_dsn_configured(self):
        fake_sdk = ModuleType("sentry_sdk")
        fake_sdk.init = MagicMock()
        with patch.dict(sys.modules, {"sentry_sdk": fake_sdk}):
            result = init_sentry(dsn="https://public@example.ingest.sentry.io/1", environment="production")

        assert result is True
        fake_sdk.init.assert_called_once()
        kwargs = fake_sdk.init.call_args.kwargs
        assert kwargs["dsn"] == "https://public@example.ingest.sentry.io/1"
        assert kwargs["environment"] == "production"

    def test_send_slack_alert_skips_without_webhook_and_posts_when_configured(self):
        assert send_slack_alert("DB down", webhook_url="") is False

        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        with patch("app.utils.monitoring.httpx.post", return_value=mock_resp) as mock_post:
            ok = send_slack_alert(
                "API health check failed",
                level="critical",
                webhook_url="https://hooks.slack.com/services/T000/B000/XXXX",
            )

        assert ok is True
        mock_post.assert_called_once()
        assert mock_post.call_args.kwargs["json"]["text"] == "[CRITICAL] API health check failed"

    def test_send_slack_alert_returns_false_on_http_error(self):
        with patch("app.utils.monitoring.httpx.post", side_effect=RuntimeError("network error")):
            assert (
                send_slack_alert(
                    "Worker crashed",
                    webhook_url="https://hooks.slack.com/services/T000/B000/XXXX",
                )
                is False
            )
