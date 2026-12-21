"""Property-based tests for lead quality scoring and tier assignment.

Validates: Requirements 17.1, 17.6, 17.7, 17.8

Property 10: Lead Score Range Constraint
Property 11: Lead Tier Assignment Consistency
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from app.services.scoring_service import (
    BusinessProfile,
    Lead,
    ScoringRules,
    assign_lead_tier,
    calculate_lead_score,
)

# ---------------------------------------------------------------------------
# Shared strategies
# ---------------------------------------------------------------------------

_optional_text_st = st.one_of(st.none(), st.text(min_size=0, max_size=50))

_lead_st = st.builds(
    Lead,
    company_name=_optional_text_st,
    phone=_optional_text_st,
    email=_optional_text_st,
    industry=_optional_text_st,
    website=_optional_text_st,
    linkedin_url=_optional_text_st,
    contact_person=_optional_text_st,
    city=_optional_text_st,
    company_size=_optional_text_st,
    email_valid=st.booleans(),
    phone_valid=st.booleans(),
    website_active=st.booleans(),
)

_profile_st = st.builds(
    BusinessProfile,
    target_industries=st.lists(st.text(min_size=0, max_size=30), max_size=5),
    geographic_focus=st.lists(st.text(min_size=0, max_size=30), max_size=5),
    target_company_size=_optional_text_st,
)

_rules_st = st.builds(
    ScoringRules,
    min_score=st.integers(min_value=0, max_value=100),
)


# ---------------------------------------------------------------------------
# Property 10: Lead Score Range Constraint
# Validates: Requirements 17.1
# ---------------------------------------------------------------------------


class TestLeadScoreRangeProperties:
    """Property 10: Lead Score Range Constraint — Validates: Requirements 17.1"""

    @settings(max_examples=200)
    @given(lead=_lead_st, profile=_profile_st, rules=_rules_st)
    def test_score_always_within_0_to_100(
        self,
        lead: Lead,
        profile: BusinessProfile,
        rules: ScoringRules,
    ) -> None:
        """**Validates: Requirements 17.1**

        Property: for any lead, business profile, and scoring rules,
        calculate_lead_score() must return an int in [0, 100].
        """
        score = calculate_lead_score(lead, profile, rules)
        assert isinstance(score, int)
        assert 0 <= score <= 100, f"Score {score} out of [0, 100] bounds"


# ---------------------------------------------------------------------------
# Property 11: Lead Tier Assignment Consistency
# Validates: Requirements 17.6, 17.7, 17.8
# ---------------------------------------------------------------------------

_TIER_ORDER = {"cold": 0, "warm": 1, "hot": 2}


class TestLeadTierConsistencyProperties:
    """Property 11: Lead Tier Assignment Consistency — Validates: Requirements 17.6, 17.7, 17.8"""

    @settings(max_examples=200)
    @given(score=st.integers(min_value=0, max_value=100))
    def test_tier_assignment_matches_score_ranges_without_gaps_or_overlaps(
        self,
        score: int,
    ) -> None:
        """**Validates: Requirements 17.6, 17.7, 17.8**

        Property: for any score in [0, 100], assign_lead_tier() returns
        'hot' for >= 80, 'warm' for 60..79, and 'cold' for < 60.
        """
        tier = assign_lead_tier(score)
        assert tier in {"hot", "warm", "cold"}

        if score >= 80:
            assert tier == "hot"
        elif score >= 60:
            assert tier == "warm"
        else:
            assert tier == "cold"

    @settings(max_examples=200)
    @given(
        score_low=st.integers(min_value=-1000, max_value=1000),
        score_high=st.integers(min_value=-1000, max_value=1000),
    )
    def test_tier_assignment_is_monotonic(
        self,
        score_low: int,
        score_high: int,
    ) -> None:
        """**Validates: Requirements 17.6, 17.7, 17.8**

        Property: if s1 <= s2, then tier(s1) <= tier(s2) under cold < warm < hot.
        """
        s1, s2 = min(score_low, score_high), max(score_low, score_high)
        assert _TIER_ORDER[assign_lead_tier(s1)] <= _TIER_ORDER[assign_lead_tier(s2)]

    @settings(max_examples=150)
    @given(lead=_lead_st, profile=_profile_st, rules=_rules_st)
    def test_calculated_score_maps_to_valid_consistent_tier(
        self,
        lead: Lead,
        profile: BusinessProfile,
        rules: ScoringRules,
    ) -> None:
        """**Validates: Requirements 17.1, 17.6, 17.7, 17.8**

        Property: end-to-end scoring and tier assignment always yields a valid
        tier consistent with the computed score.
        """
        score = calculate_lead_score(lead, profile, rules)
        tier = assign_lead_tier(score)
        if score >= 80:
            assert tier == "hot"
        elif score >= 60:
            assert tier == "warm"
        else:
            assert tier == "cold"
