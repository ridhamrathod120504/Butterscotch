"""Unit tests for cost tracking and trial budget enforcement (Req 24.1–24.8)."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

if "tiktoken" not in sys.modules:
    try:
        import tiktoken  # noqa: F401
    except ModuleNotFoundError:
        sys.modules["tiktoken"] = MagicMock()

from app.services.cost_service import (
    BudgetExceededError,
    CostTracker,
    TRIAL_BUDGET_LIMIT_USD,
)
from app.services.llm_service import LLMService
from app.tasks.scraping_tasks import store_lead_batch


def _run_sync_coro(coro):
    """Drive a non-blocking coroutine without creating a Windows ProactorEventLoop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


class TestCostTracker:
    def test_calculates_gpt4o_mini_token_and_proxy_costs(self):
        tracker = CostTracker(proxy_cost_per_request=0.002)
        # 1M input ($0.15) + 1M output ($0.60) = $0.75
        tracker.record_token_usage(1_000_000, 1_000_000)
        # 10 proxy requests * $0.002 = $0.02
        tracker.record_proxy_requests(10)

        assert tracker.openai_cost_usd == pytest.approx(0.75)
        assert tracker.proxy_cost_usd == pytest.approx(0.02)
        assert tracker.total_cost_usd == pytest.approx(0.77)
        assert tracker.cost_per_lead(100) == pytest.approx(0.0077)
        assert tracker.cost_per_lead(0) == 0.0

    def test_enforces_one_dollar_trial_budget_limit(self):
        tracker = CostTracker(budget_limit_usd=TRIAL_BUDGET_LIMIT_USD)
        tracker.record_token_usage(2_000_000, 1_000_000)  # $0.30 + $0.60 = $0.90
        tracker.assert_within_budget()

        assert tracker.would_exceed_budget(0.15) is True
        with pytest.raises(BudgetExceededError):
            tracker.assert_within_budget(0.15)

        unlimited = CostTracker(budget_limit_usd=None)
        unlimited.record_token_usage(10_000_000, 10_000_000)
        unlimited.assert_within_budget()


class TestLLMServiceCostTracking:
    def test_llm_service_records_completion_token_usage(self):
        tracker = CostTracker()
        svc = LLMService(cost_tracker=tracker)

        mock_completion = SimpleNamespace(
            usage=SimpleNamespace(prompt_tokens=1500, completion_tokens=500)
        )
        mock_completions = MagicMock()
        mock_completions.create_with_completion = AsyncMock(
            return_value=({"ok": True}, mock_completion)
        )
        svc._instructor_client = SimpleNamespace(
            chat=SimpleNamespace(completions=mock_completions)
        )

        result = _run_sync_coro(
            svc._invoke_structured_completion(
                messages=[{"role": "user", "content": "Hello"}],
                response_model=dict,
                temperature=0.1,
            )
        )

        assert result == {"ok": True}
        assert tracker.input_tokens == 1500
        assert tracker.output_tokens == 500
        assert tracker.total_cost_usd > 0


class TestBatchCostPersistence:
    def test_store_lead_batch_records_cost_usd(self):
        mock_db = MagicMock()
        mock_db.bulk_create_leads.return_value = [{"id": "lead-1", "lead_score": 80}]
        tracker = CostTracker()
        tracker.record_token_usage(1_000_000, 500_000)  # $0.15 + $0.30 = $0.45

        _, metrics = store_lead_batch(
            mock_db,
            business_id="biz-1",
            batch_id="batch-1",
            unique_leads=[{"company_name": "Acme", "lead_score": 80}],
            total_leads_found=5,
            total_leads_valid=2,
            started_at=datetime.now(tz=timezone.utc),
            cost_tracker=tracker,
        )

        assert metrics["cost_usd"] == pytest.approx(0.45)
        mock_db.update_batch.assert_called_once()
