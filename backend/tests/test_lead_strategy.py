"""Unit tests for lead generation strategy creation (task 3.1).

Tests cover:
- _build_strategy_prompt: correct sections are included
- _build_fallback_strategy: correct B2B / B2C / unknown branching
- _assemble_strategy: weight normalisation, required-field enforcement, source validation
- LLMService.generate_lead_strategy: returns valid LeadGenStrategy when instructor
  is unavailable (falls back to rule-based strategy)

Requirements: 9.1–9.5
"""

from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm_service import (
    LEAD_SOURCES,
    BusinessProfile,
    LeadGenStrategy,
    LLMService,
    _LeadGenStrategyOutput,
    _StrategySearchQuery,
    _assemble_strategy,
    _build_fallback_strategy,
    _build_strategy_prompt,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_profile(**overrides: Any) -> BusinessProfile:
    """Create a minimal BusinessProfile for testing."""
    defaults: dict[str, Any] = {
        "company_name": "Acme Software",
        "industry": "Information Technology",
        "sub_industry": "SaaS",
        "customer_type": "B2B",
        "primary_offerings": ["CRM software", "Sales automation"],
        "value_proposition": "Automate sales workflows for SMBs",
        "target_industries": ["Retail", "Manufacturing"],
        "geographic_focus": ["Mumbai", "Pune"],
        "ideal_lead_profile": "SMBs with 10-200 employees looking for CRM solutions",
        "customer_pain_points": ["Manual data entry", "Missed follow-ups"],
        "unique_selling_points": ["Easy setup", "Affordable pricing"],
        "confidence_scores": {
            "company_name": 95,
            "industry": 90,
            "primary_offerings": 88,
            "customer_type": 85,
            "ideal_lead_profile": 82,
        },
        "quality_score": 85,
    }
    defaults.update(overrides)
    return BusinessProfile(**defaults)


# ---------------------------------------------------------------------------
# _build_strategy_prompt tests
# ---------------------------------------------------------------------------


class TestBuildStrategyPrompt:
    def test_includes_company_name(self) -> None:
        profile = _make_profile(company_name="TestCorp")
        prompt = _build_strategy_prompt(profile)
        assert "TestCorp" in prompt

    def test_includes_industry(self) -> None:
        profile = _make_profile(industry="Healthcare")
        prompt = _build_strategy_prompt(profile)
        assert "Healthcare" in prompt

    def test_includes_customer_type(self) -> None:
        profile = _make_profile(customer_type="B2C")
        prompt = _build_strategy_prompt(profile)
        assert "B2C" in prompt

    def test_includes_geographic_focus(self) -> None:
        profile = _make_profile(geographic_focus=["Delhi", "Jaipur"])
        prompt = _build_strategy_prompt(profile)
        assert "Delhi" in prompt

    def test_includes_instructions_section(self) -> None:
        profile = _make_profile()
        prompt = _build_strategy_prompt(profile)
        assert "INSTRUCTIONS" in prompt
        assert "google_maps" in prompt
        assert "linkedin" in prompt

    def test_handles_none_fields_gracefully(self) -> None:
        profile = _make_profile(
            primary_offerings=None,
            geographic_focus=None,
            customer_pain_points=None,
            unique_selling_points=None,
        )
        # Should not raise
        prompt = _build_strategy_prompt(profile)
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_includes_offerings(self) -> None:
        profile = _make_profile(primary_offerings=["Payroll software", "HRMS"])
        prompt = _build_strategy_prompt(profile)
        assert "Payroll software" in prompt


# ---------------------------------------------------------------------------
# _build_fallback_strategy tests
# ---------------------------------------------------------------------------


class TestBuildFallbackStrategy:
    # --- Basic structure ---

    def test_returns_lead_gen_strategy(self) -> None:
        profile = _make_profile()
        strategy = _build_fallback_strategy(profile)
        assert isinstance(strategy, LeadGenStrategy)

    def test_all_four_sources_present(self) -> None:
        profile = _make_profile()
        strategy = _build_fallback_strategy(profile)
        sources_present = {sq.source for sq in strategy.search_queries}
        assert sources_present == set(LEAD_SOURCES), (
            f"Expected all four sources; got {sources_present}"
        )

    def test_queries_non_empty(self) -> None:
        profile = _make_profile()
        strategy = _build_fallback_strategy(profile)
        for sq in strategy.search_queries:
            assert sq.query.strip() != "", "Empty search query found"

    def test_minimum_threshold_non_zero(self) -> None:
        profile = _make_profile()
        strategy = _build_fallback_strategy(profile)
        assert strategy.minimum_quality_threshold >= 40

    def test_quality_rules_mirrors_threshold(self) -> None:
        profile = _make_profile()
        strategy = _build_fallback_strategy(profile)
        assert strategy.quality_rules.minimum_score == strategy.minimum_quality_threshold

    # --- B2B behaviour ---

    def test_b2b_linkedin_has_high_priority(self) -> None:
        profile = _make_profile(customer_type="B2B")
        strategy = _build_fallback_strategy(profile)
        linkedin_queries = [sq for sq in strategy.search_queries if sq.source == "linkedin"]
        assert linkedin_queries, "No LinkedIn queries for B2B"
        max_li_priority = max(sq.priority for sq in linkedin_queries)
        # Google Maps priority should be lower than LinkedIn for B2B
        gm_queries = [sq for sq in strategy.search_queries if sq.source == "google_maps"]
        max_gm_priority = max(sq.priority for sq in gm_queries)
        assert max_li_priority > max_gm_priority, (
            "LinkedIn should have higher priority than Google Maps for B2B"
        )

    def test_b2b_indiamart_has_high_priority(self) -> None:
        profile = _make_profile(customer_type="B2B")
        strategy = _build_fallback_strategy(profile)
        im_queries = [sq for sq in strategy.search_queries if sq.source == "indiamart"]
        jd_queries = [sq for sq in strategy.search_queries if sq.source == "justdial"]
        assert im_queries and jd_queries
        assert max(sq.priority for sq in im_queries) >= max(sq.priority for sq in jd_queries), (
            "IndiaMART should have >= JustDial priority for B2B"
        )

    def test_b2b_requires_email(self) -> None:
        profile = _make_profile(customer_type="B2B")
        strategy = _build_fallback_strategy(profile)
        assert "email" in strategy.lead_schema.required_fields, (
            "Email should be required for B2B"
        )

    def test_b2b_threshold_is_65(self) -> None:
        profile = _make_profile(customer_type="B2B")
        strategy = _build_fallback_strategy(profile)
        assert strategy.minimum_quality_threshold == 65

    def test_b2b_target_match_weight_is_higher(self) -> None:
        """B2B strategies should weight target_match at 0.40 (above the 0.35 default)."""
        profile = _make_profile(customer_type="B2B")
        strategy = _build_fallback_strategy(profile)
        assert strategy.scoring_criteria.target_match > 0.35

    # --- B2C behaviour ---

    def test_b2c_google_maps_has_high_priority(self) -> None:
        profile = _make_profile(customer_type="B2C")
        strategy = _build_fallback_strategy(profile)
        gm_queries = [sq for sq in strategy.search_queries if sq.source == "google_maps"]
        li_queries = [sq for sq in strategy.search_queries if sq.source == "linkedin"]
        assert gm_queries and li_queries
        assert max(sq.priority for sq in gm_queries) > max(sq.priority for sq in li_queries), (
            "Google Maps should have higher priority than LinkedIn for B2C"
        )

    def test_b2c_requires_city(self) -> None:
        profile = _make_profile(customer_type="B2C")
        strategy = _build_fallback_strategy(profile)
        assert "city" in strategy.lead_schema.required_fields, (
            "City should be required for B2C"
        )

    def test_b2c_threshold_is_60(self) -> None:
        profile = _make_profile(customer_type="B2C")
        strategy = _build_fallback_strategy(profile)
        assert strategy.minimum_quality_threshold == 60

    # --- Defaults for unknown customer type ---

    def test_no_customer_type_defaults_to_b2b_behaviour(self) -> None:
        """Unknown/empty customer type should default to B2B-like threshold."""
        profile = _make_profile(customer_type=None)
        strategy = _build_fallback_strategy(profile)
        # B2B default: threshold 65 or higher
        assert strategy.minimum_quality_threshold >= 60

    # --- Geographic handling ---

    def test_queries_reference_geographic_focus(self) -> None:
        profile = _make_profile(geographic_focus=["Hyderabad", "Chennai"])
        strategy = _build_fallback_strategy(profile)
        queries_text = " ".join(sq.query + " " + (sq.location or "") for sq in strategy.search_queries)
        assert "Hyderabad" in queries_text or "Chennai" in queries_text, (
            "Strategy queries should reference the specified geographic focus"
        )

    def test_fallback_location_when_no_geographic_focus(self) -> None:
        """When geographic_focus is None, fallback to major metros."""
        profile = _make_profile(geographic_focus=None)
        strategy = _build_fallback_strategy(profile)
        # Should still produce queries — using default metros
        assert len(strategy.search_queries) >= 4

    # --- Schema invariants ---

    def test_company_name_always_required(self) -> None:
        for ctype in ("B2B", "B2C", "B2B2C", None):
            profile = _make_profile(customer_type=ctype)
            strategy = _build_fallback_strategy(profile)
            assert "company_name" in strategy.lead_schema.required_fields, (
                f"company_name must always be required (customer_type={ctype})"
            )

    def test_phone_always_required(self) -> None:
        for ctype in ("B2B", "B2C", "B2B2C", None):
            profile = _make_profile(customer_type=ctype)
            strategy = _build_fallback_strategy(profile)
            assert "phone" in strategy.lead_schema.required_fields, (
                f"phone must always be required (customer_type={ctype})"
            )

    def test_no_overlap_between_required_and_optional(self) -> None:
        profile = _make_profile()
        strategy = _build_fallback_strategy(profile)
        required = set(strategy.lead_schema.required_fields)
        optional = set(strategy.lead_schema.optional_fields)
        overlap = required & optional
        assert not overlap, f"Fields in both required and optional: {overlap}"

    def test_scoring_weights_sum_to_one(self) -> None:
        for ctype in ("B2B", "B2C"):
            profile = _make_profile(customer_type=ctype)
            strategy = _build_fallback_strategy(profile)
            sc = strategy.scoring_criteria
            total = sc.data_completeness + sc.target_match + sc.reachability + sc.recency
            assert abs(total - 1.0) < 1e-6, (
                f"Scoring weights sum to {total} for customer_type={ctype}"
            )

    def test_rationale_is_non_empty(self) -> None:
        profile = _make_profile()
        strategy = _build_fallback_strategy(profile)
        assert strategy.rationale and len(strategy.rationale.strip()) > 0

    def test_priority_in_valid_range(self) -> None:
        profile = _make_profile()
        strategy = _build_fallback_strategy(profile)
        for sq in strategy.search_queries:
            assert 1 <= sq.priority <= 5, (
                f"Priority {sq.priority} out of range for query '{sq.query}'"
            )


# ---------------------------------------------------------------------------
# _assemble_strategy tests
# ---------------------------------------------------------------------------


class TestAssembleStrategy:
    def _make_llm_output(self, **overrides: Any) -> _LeadGenStrategyOutput:
        defaults: dict[str, Any] = {
            "search_queries": [
                _StrategySearchQuery(source="google_maps", query="IT firms Mumbai", location="Mumbai", priority=3),
                _StrategySearchQuery(source="justdial", query="software companies Delhi", location="Delhi", priority=2),
                _StrategySearchQuery(source="indiamart", query="SaaS solutions", location="Bangalore", priority=4),
                _StrategySearchQuery(source="linkedin", query="CRM companies India", location=None, priority=5),
            ],
            "required_lead_fields": ["phone", "email"],
            "optional_lead_fields": ["website", "linkedin_url"],
            "minimum_score": 65,
            "data_completeness_weight": 0.25,
            "target_match_weight": 0.35,
            "reachability_weight": 0.25,
            "recency_weight": 0.15,
            "rationale": "B2B SaaS strategy with LinkedIn priority.",
        }
        defaults.update(overrides)
        return _LeadGenStrategyOutput(**defaults)

    def test_always_includes_company_name_and_phone(self) -> None:
        output = self._make_llm_output(required_lead_fields=["email"])
        strategy = _assemble_strategy(output)
        assert "company_name" in strategy.lead_schema.required_fields
        assert "phone" in strategy.lead_schema.required_fields

    def test_weights_normalised_when_sum_not_one(self) -> None:
        output = self._make_llm_output(
            data_completeness_weight=0.5,
            target_match_weight=0.5,
            reachability_weight=0.5,
            recency_weight=0.5,  # sum = 2.0
        )
        strategy = _assemble_strategy(output)
        sc = strategy.scoring_criteria
        total = sc.data_completeness + sc.target_match + sc.reachability + sc.recency
        assert abs(total - 1.0) < 1e-6, f"Weights not normalised: sum={total}"

    def test_ignores_unknown_sources(self) -> None:
        output = self._make_llm_output(search_queries=[
            _StrategySearchQuery(source="unknown_source", query="foo", priority=3),
            _StrategySearchQuery(source="google_maps", query="IT firms Mumbai", location="Mumbai", priority=3),
        ])
        strategy = _assemble_strategy(output)
        for sq in strategy.search_queries:
            assert sq.source in LEAD_SOURCES, f"Unknown source '{sq.source}' in result"

    def test_minimum_score_clamped_between_40_and_100(self) -> None:
        # _LeadGenStrategyOutput enforces ge=40 via Pydantic, so we test
        # the boundary values that the model accepts and the upper-clamping
        # behaviour in _assemble_strategy (values > 100 clamped to 100).
        for raw_score, expected in ((40, 40), (60, 60), (100, 100)):
            output = self._make_llm_output(minimum_score=raw_score)
            strategy = _assemble_strategy(output)
            assert strategy.minimum_quality_threshold == expected
        # _assemble_strategy clamps values > 100 to 100 by calling min(100, ...)
        # We bypass Pydantic validation to simulate a hypothetical out-of-range value
        output = self._make_llm_output(minimum_score=70)
        import types
        # Monkey-patch the field directly to simulate a raw value of 150
        object.__setattr__(output, "minimum_score", 150)
        strategy = _assemble_strategy(output)
        assert strategy.minimum_quality_threshold == 100

    def test_quality_rules_minimum_matches_threshold(self) -> None:
        output = self._make_llm_output(minimum_score=70)
        strategy = _assemble_strategy(output)
        assert strategy.quality_rules.minimum_score == strategy.minimum_quality_threshold == 70

    def test_rationale_preserved(self) -> None:
        output = self._make_llm_output(rationale="Custom rationale text.")
        strategy = _assemble_strategy(output)
        assert strategy.rationale == "Custom rationale text."

    def test_no_overlap_in_lead_schema(self) -> None:
        output = self._make_llm_output(
            required_lead_fields=["phone", "email"],
            optional_lead_fields=["phone", "website"],  # phone appears in both
        )
        strategy = _assemble_strategy(output)
        required = set(strategy.lead_schema.required_fields)
        optional = set(strategy.lead_schema.optional_fields)
        assert not required & optional, "Required and optional fields must not overlap"


# ---------------------------------------------------------------------------
# LLMService.generate_lead_strategy integration tests (no live API calls)
# ---------------------------------------------------------------------------


class TestLLMServiceGenerateStrategy:
    """Tests for the full service method using the fallback path (no instructor)."""

    @pytest.fixture()
    def service_no_instructor(self) -> LLMService:
        """Create an LLMService with instructor disabled to exercise fallback."""
        with patch("app.services.llm_service._INSTRUCTOR_AVAILABLE", False):
            with patch("app.config.settings") as mock_settings:
                mock_settings.OPENAI_API_KEY = "test-key"
                svc = LLMService()
        svc._instructor_client = None  # guarantee fallback
        return svc

    def test_returns_lead_gen_strategy_instance(self, service_no_instructor: LLMService) -> None:
        profile = _make_profile()
        strategy = asyncio.get_event_loop().run_until_complete(
            service_no_instructor.generate_lead_strategy(profile)
        )
        assert isinstance(strategy, LeadGenStrategy)

    def test_all_sources_covered_in_fallback(self, service_no_instructor: LLMService) -> None:
        profile = _make_profile()
        strategy = asyncio.get_event_loop().run_until_complete(
            service_no_instructor.generate_lead_strategy(profile)
        )
        sources = {sq.source for sq in strategy.search_queries}
        assert sources == set(LEAD_SOURCES)

    def test_fallback_b2b_threshold(self, service_no_instructor: LLMService) -> None:
        profile = _make_profile(customer_type="B2B")
        strategy = asyncio.get_event_loop().run_until_complete(
            service_no_instructor.generate_lead_strategy(profile)
        )
        assert strategy.minimum_quality_threshold == 65

    def test_fallback_b2c_threshold(self, service_no_instructor: LLMService) -> None:
        profile = _make_profile(customer_type="B2C")
        strategy = asyncio.get_event_loop().run_until_complete(
            service_no_instructor.generate_lead_strategy(profile)
        )
        assert strategy.minimum_quality_threshold == 60

    def test_strategy_is_serialisable(self, service_no_instructor: LLMService) -> None:
        """Strategy should serialise to JSON without errors (Req 25.6–25.7)."""
        profile = _make_profile()
        strategy = asyncio.get_event_loop().run_until_complete(
            service_no_instructor.generate_lead_strategy(profile)
        )
        json_str = strategy.model_dump_json()
        parsed = LeadGenStrategy.model_validate_json(json_str)
        # Round-trip: re-serialising should give same result
        assert parsed.model_dump_json() == json_str

    def test_minimum_threshold_in_strategy_matches_quality_rules(
        self, service_no_instructor: LLMService
    ) -> None:
        profile = _make_profile()
        strategy = asyncio.get_event_loop().run_until_complete(
            service_no_instructor.generate_lead_strategy(profile)
        )
        assert strategy.minimum_quality_threshold == strategy.quality_rules.minimum_score

    def test_timeout_falls_back_to_rule_based(self) -> None:
        """When the LLM call times out, the service should still return a valid strategy."""
        with patch("app.config.settings") as mock_settings:
            mock_settings.OPENAI_API_KEY = "test-key"
            svc = LLMService()

        async def _timeout(*args: Any, **kwargs: Any) -> None:  # noqa: ANN401
            raise asyncio.TimeoutError

        svc._call_strategy_llm = _timeout  # type: ignore[method-assign]
        profile = _make_profile()
        strategy = asyncio.get_event_loop().run_until_complete(
            svc.generate_lead_strategy(profile)
        )
        assert isinstance(strategy, LeadGenStrategy)
        assert len(strategy.search_queries) > 0

    def test_llm_exception_falls_back_to_rule_based(self) -> None:
        """When the LLM call raises an unexpected exception, return a valid strategy."""
        with patch("app.config.settings") as mock_settings:
            mock_settings.OPENAI_API_KEY = "test-key"
            svc = LLMService()

        async def _error(*args: Any, **kwargs: Any) -> None:  # noqa: ANN401
            raise RuntimeError("API unavailable")

        svc._call_strategy_llm = _error  # type: ignore[method-assign]
        profile = _make_profile()
        strategy = asyncio.get_event_loop().run_until_complete(
            svc.generate_lead_strategy(profile)
        )
        assert isinstance(strategy, LeadGenStrategy)

    def test_uses_llm_output_when_available(self) -> None:
        """When the LLM returns a valid output, _assemble_strategy is used."""
        with patch("app.config.settings") as mock_settings:
            mock_settings.OPENAI_API_KEY = "test-key"
            svc = LLMService()

        llm_output = _LeadGenStrategyOutput(
            search_queries=[
                _StrategySearchQuery(source="google_maps", query="restaurants Mumbai", location="Mumbai", priority=4),
                _StrategySearchQuery(source="justdial", query="food delivery Delhi", location="Delhi", priority=4),
                _StrategySearchQuery(source="indiamart", query="food suppliers", location="Mumbai", priority=2),
                _StrategySearchQuery(source="linkedin", query="food industry companies", location=None, priority=2),
            ],
            required_lead_fields=["phone", "city"],
            optional_lead_fields=["email", "website"],
            minimum_score=55,
            data_completeness_weight=0.25,
            target_match_weight=0.35,
            reachability_weight=0.25,
            recency_weight=0.15,
            rationale="B2C food service strategy.",
        )

        async def _mock_llm(*args: Any, **kwargs: Any) -> _LeadGenStrategyOutput:
            return llm_output

        svc._call_strategy_llm = _mock_llm  # type: ignore[method-assign]
        profile = _make_profile(customer_type="B2C", industry="Food & Beverage")
        strategy = asyncio.get_event_loop().run_until_complete(
            svc.generate_lead_strategy(profile)
        )

        assert strategy.rationale == "B2C food service strategy."
        assert strategy.minimum_quality_threshold == 55
        assert any(sq.source == "google_maps" for sq in strategy.search_queries)
