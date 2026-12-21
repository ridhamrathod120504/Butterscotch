"""Unit tests for structured JSON logging, rotation, and request/task logging (Req 26.1–26.6)."""

from __future__ import annotations

import json
import logging
import logging.handlers
from types import SimpleNamespace

from starlette.responses import JSONResponse

from app.utils.logging import (
    JsonFormatter,
    RequestLoggingMiddleware,
    configure_logging,
    log_celery_task,
)


def _run_sync_coro(coro):
    """Drive a non-blocking coroutine without creating a Windows ProactorEventLoop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


class TestStructuredLogging:
    def test_json_formatter_includes_extra_and_exception_traceback(self):
        formatter = JsonFormatter()
        try:
            raise ValueError("boom")
        except ValueError as exc:
            record = logging.LogRecord(
                name="app.test",
                level=logging.ERROR,
                pathname=__file__,
                lineno=42,
                msg="Something failed",
                args=(),
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            record.source = "google_maps"
            record.query = "dentist Delhi"

        payload = json.loads(formatter.format(record))
        assert payload["level"] == "ERROR"
        assert payload["logger"] == "app.test"
        assert payload["message"] == "Something failed"
        assert payload["source"] == "google_maps"
        assert payload["query"] == "dentist Delhi"
        assert "ValueError: boom" in payload["exc_info"]

    def test_configure_logging_sets_daily_rotation_with_30_day_retention(self, tmp_path):
        log_path = tmp_path / "app.log"
        root = logging.getLogger()
        previous_handlers = root.handlers[:]
        try:
            configure_logging(force=True, log_file=str(log_path), backup_count=30)
            rotating = [
                h
                for h in root.handlers
                if isinstance(h, logging.handlers.TimedRotatingFileHandler)
            ]
            assert len(rotating) == 1
            assert rotating[0].when == "MIDNIGHT"
            assert rotating[0].backupCount == 30
        finally:
            for h in root.handlers[:]:
                h.close()
                root.removeHandler(h)
            for h in previous_handlers:
                root.addHandler(h)

    def test_request_logging_middleware_logs_endpoint_user_status_and_duration(self, caplog):
        middleware = RequestLoggingMiddleware(app=lambda scope, receive, send: None)
        fake_request = SimpleNamespace(
            method="GET",
            url=SimpleNamespace(path="/api/v1/leads"),
            state=SimpleNamespace(user_id="user-123"),
        )

        async def _call_next(_req):
            return JSONResponse({"ok": True}, status_code=200)

        with caplog.at_level(logging.INFO, logger="app.api.requests"):
            resp = _run_sync_coro(middleware.dispatch(fake_request, _call_next))

        assert resp.status_code == 200
        records = [r for r in caplog.records if r.name == "app.api.requests"]
        assert len(records) == 1
        rec = records[0]
        assert rec.endpoint == "/api/v1/leads"
        assert rec.user_id == "user-123"
        assert rec.status == 200
        assert rec.response_time_ms >= 0

    def test_log_celery_task_emits_task_id_status_and_duration(self, caplog):
        with caplog.at_level(logging.INFO, logger="app.celery.tasks"):
            log_celery_task(
                task_id="task-abc",
                task_name="app.tasks.scraping_tasks.scrape_leads",
                status="success",
                duration_ms=123.45,
            )

        records = [r for r in caplog.records if r.name == "app.celery.tasks"]
        assert len(records) == 1
        assert records[0].task_id == "task-abc"
        assert records[0].status == "success"
        assert records[0].duration_ms == 123.45
