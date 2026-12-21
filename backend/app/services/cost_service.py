"""Cost tracking and trial budget enforcement for LLM and scraping jobs.

Requirements covered: 24.1–24.8
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

GPT4O_MINI_INPUT_COST_PER_1M = 0.15
GPT4O_MINI_OUTPUT_COST_PER_1M = 0.60
DEFAULT_PROXY_COST_PER_REQUEST = 0.001
TRIAL_BUDGET_LIMIT_USD = 1.00


class BudgetExceededError(RuntimeError):
    """Raised when a batch would exceed the customer's budget limit."""


@dataclass
class CostTracker:
    """Tracks OpenAI token usage and proxy requests for a batch or service instance."""

    input_tokens: int = 0
    output_tokens: int = 0
    proxy_requests: int = 0
    proxy_cost_per_request: float = DEFAULT_PROXY_COST_PER_REQUEST
    budget_limit_usd: Optional[float] = TRIAL_BUDGET_LIMIT_USD

    def record_token_usage(self, input_tokens: int, output_tokens: int) -> None:
        """Accumulate OpenAI input and output token counts."""
        self.input_tokens += max(0, int(input_tokens))
        self.output_tokens += max(0, int(output_tokens))

    def record_proxy_requests(self, count: int = 1) -> None:
        """Accumulate proxy request counts."""
        self.proxy_requests += max(0, int(count))

    @property
    def openai_cost_usd(self) -> float:
        """Compute OpenAI cost using GPT-4o-mini rates ($0.15/1M in, $0.60/1M out)."""
        input_cost = (self.input_tokens / 1_000_000) * GPT4O_MINI_INPUT_COST_PER_1M
        output_cost = (self.output_tokens / 1_000_000) * GPT4O_MINI_OUTPUT_COST_PER_1M
        return input_cost + output_cost

    @property
    def proxy_cost_usd(self) -> float:
        """Compute total proxy request cost."""
        return self.proxy_requests * self.proxy_cost_per_request

    @property
    def total_cost_usd(self) -> float:
        """Return total batch cost rounded to 4 decimal places."""
        return round(self.openai_cost_usd + self.proxy_cost_usd, 4)

    def cost_per_lead(self, total_leads_stored: int) -> float:
        """Return cost per stored lead, or 0.0 when no leads were stored."""
        if total_leads_stored <= 0:
            return 0.0
        return round(self.total_cost_usd / total_leads_stored, 4)

    def would_exceed_budget(self, additional_cost_usd: float = 0.0) -> bool:
        """Return True if current + additional cost exceeds ``budget_limit_usd``."""
        if self.budget_limit_usd is None:
            return False
        return (self.total_cost_usd + max(0.0, additional_cost_usd)) > self.budget_limit_usd

    def assert_within_budget(self, additional_cost_usd: float = 0.0) -> None:
        """Raise ``BudgetExceededError`` when ``would_exceed_budget`` is True."""
        if self.would_exceed_budget(additional_cost_usd):
            raise BudgetExceededError(
                f"Batch cost ${self.total_cost_usd + max(0.0, additional_cost_usd):.4f} "
                f"exceeds budget limit of ${self.budget_limit_usd:.2f}"
            )

    def to_dict(self, total_leads_stored: int = 0) -> dict[str, float | int]:
        """Serialize cost breakdown for logging and API responses."""
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "proxy_requests": self.proxy_requests,
            "openai_cost_usd": round(self.openai_cost_usd, 4),
            "proxy_cost_usd": round(self.proxy_cost_usd, 4),
            "cost_usd": self.total_cost_usd,
            "cost_per_lead": self.cost_per_lead(total_leads_stored),
        }
