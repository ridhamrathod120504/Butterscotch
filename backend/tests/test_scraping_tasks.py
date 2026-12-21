"""Unit tests for the Celery lead scraping task (app.tasks.scraping_tasks).

Requirements covered: 11.1, 11.2, 11.9, 19.6, 19.7
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

if "tiktoken" not in sys.modules:
    try:
        import tiktoken  # noqa: F401
    except ModuleNotFoundError:
        sys.modules["tiktoken"] = MagicMock()

from app.scrapers.base_scraper import RawLead, SearchQuery
from app.tasks.scraping_tasks import (
    _run_scraper_for_source,
    scrape_leads,
    store_lead_batch,
)


def _run_sync_coro(coro):
    """Drive a non-blocking coroutine without creating a Windows ProactorEventLoop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def _make_lead(name: str, phone: str, email: str = "info@example.com") -> RawLead:
    return RawLead(
        company_name=name,
        phone=phone,
        email=email,
        industry="Technology",
        city="Mumbai",
        website="https://example.com",
        source="google_maps",
    )


class TestScrapeLeadsTask:
    def test_pipeline_scrapes_validates_scores_dedups_and_stores(self):
        mock_db = MagicMock()
        mock_db.get_business.return_value = {
            "id": "biz-1",
            "industry": "Technology",
            "target_industries": ["Technology"],
            "geographic_focus": ["Mumbai"],
        }
        mock_db.client.table.return_value.select.return_value.eq.return_value.in_.return_value.execute.return_value.data = []
        mock_db.bulk_create_leads.side_effect = lambda records: records

        lead_a = _make_lead("Acme Tech Pvt Ltd", "+919876543210")
        lead_a_dup = _make_lead("ACME TECH", "9876543210")
        lead_b = _make_lead("Beta Solutions", "9123456789")

        fake_loop = MagicMock()
        fake_loop.run_until_complete.side_effect = lambda coro: (
            [lead_a, lead_a_dup, lead_b],
            [],
        )

        with (
            patch("app.tasks.scraping_tasks.DatabaseService", return_value=mock_db),
            patch("app.tasks.scraping_tasks.get_redis_client", return_value=MagicMock()),
            patch("app.tasks.scraping_tasks._broadcast") as mock_broadcast,
            patch("app.tasks.scraping_tasks._scrape_all_sources_parallel", return_value=MagicMock()),
            patch("app.tasks.scraping_tasks.asyncio.new_event_loop", return_value=fake_loop),
            patch("app.tasks.scraping_tasks.broadcast_completion", new_callable=MagicMock) as mock_done,
            patch("app.tasks.scraping_tasks.validate_lead") as mock_validate,
        ):
            mock_validate.return_value = MagicMock(
                email_valid=True,
                phone_valid=True,
                website_active=True,
                data_completeness=100,
            )

            result = scrape_leads.run(
                batch_id="batch-1",
                business_id="biz-1",
                settings={"minimum_score": 40, "target_count": 50},
            )

        assert result["status"] == "completed"
        assert result["scraped_count"] == 3
        assert result["stored_count"] == 2
        mock_db.bulk_create_leads.assert_called_once()
        stored_records = mock_db.bulk_create_leads.call_args[0][0]
        assert len(stored_records) == 2
        assert all(r["pipeline_stage"] == "new" for r in stored_records)
        assert all(r["generation_batch_id"] == "batch-1" for r in stored_records)
        assert all("search_vector" not in r for r in stored_records)
        assert all("lead_score" in r for r in stored_records)
        mock_done.assert_called_once()
        assert mock_broadcast.call_count >= 1

    def test_run_scraper_for_source_isolates_failures(self):
        """Req 11.9, 23.8: if a scraper fails, log error, record error msg, and continue."""
        failing_scraper = MagicMock()
        failing_scraper.search = AsyncMock(side_effect=RuntimeError("Playwright crashed"))

        result_failed, errors_failed = _run_sync_coro(
            _run_scraper_for_source(
                "google_maps",
                failing_scraper,
                [SearchQuery(keywords="tech", location="Mumbai")],
            )
        )
        assert result_failed == []
        assert len(errors_failed) == 1
        assert "Playwright crashed" in errors_failed[0]

        working_scraper = MagicMock()
        expected = [_make_lead("Surviving Lead", "9876543210")]
        working_scraper.search = AsyncMock(return_value=expected)

        result_ok, errors_ok = _run_sync_coro(
            _run_scraper_for_source(
                "justdial",
                working_scraper,
                [SearchQuery(keywords="tech", location="Mumbai")],
            )
        )
        assert result_ok == expected
        assert errors_ok == []

    def test_marks_batch_failed_on_unexpected_error(self):
        mock_db = MagicMock()
        mock_db.get_business.side_effect = ValueError("DB error")

        with (
            patch("app.tasks.scraping_tasks.DatabaseService", return_value=mock_db),
            patch("app.tasks.scraping_tasks.get_redis_client", return_value=MagicMock()),
            patch("app.tasks.scraping_tasks._broadcast"),
            patch("app.tasks.scraping_tasks.broadcast_failure", new_callable=MagicMock) as mock_fail,
        ):
            with pytest.raises(ValueError, match="DB error"):
                scrape_leads.run(batch_id="batch-err", business_id="biz-1", settings={})

        mock_db.update_batch.assert_any_call("batch-err", {"status": "failed"})
        mock_fail.assert_called_once()


class TestStoreLeadBatch:
    def test_records_full_batch_metrics_and_creates_batch_when_missing(self):
        mock_db = MagicMock()
        mock_db.bulk_create_leads.side_effect = lambda records: records
        mock_db.create_batch.return_value = {"id": "created-batch-1"}

        started = datetime(2026, 12, 14, 10, 0, 0, tzinfo=timezone.utc)
        completed = started + timedelta(seconds=42)

        unique_leads = [
            {
                "company_name": "Alpha",
                "contact_person": "Alice",
                "source": "google_maps",
                "lead_score": 80,
                "lead_tier": "hot",
                "fingerprint": "fp1",
            },
            {
                "company_name": "Beta",
                "contact_person": "Bob",
                "source": "indiamart",
                "lead_score": 60,
                "lead_tier": "warm",
                "fingerprint": "fp2",
            },
        ]

        stored, metrics = store_lead_batch(
            mock_db,
            business_id="biz-1",
            batch_id=None,
            unique_leads=unique_leads,
            total_leads_found=10,
            total_leads_valid=5,
            started_at=started,
            completed_at=completed,
            errors=["linkedin: timeout"],
        )

        assert len(stored) == 2
        assert stored[0]["contact_person_name"] == "Alice"
        assert stored[0]["pipeline_stage"] == "new"
        assert stored[0]["source"] == "google_maps"
        assert metrics["total_leads_found"] == 10
        assert metrics["total_leads_valid"] == 5
        assert metrics["total_leads_stored"] == 2
        assert metrics["total_leads_duplicates"] == 3
        assert metrics["average_lead_score"] == 70.0
        assert metrics["duration_seconds"] == 42
        assert metrics["errors"] == ["linkedin: timeout"]
        mock_db.create_batch.assert_called_once()
