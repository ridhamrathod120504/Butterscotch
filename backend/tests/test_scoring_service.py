"""Unit tests for the lead quality scoring service.

Requirements: 17.1–17.9
"""

from __future__ import annotations

import pytest

from app.services.scoring_service import (
    BusinessProfile,
    Lead,
    ScoringRules,
    assign_lead_tier,
    calculate_lead_score,
    filter_leads_by_threshold,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def full_profile() -> BusinessProfile:
    return BusinessProfile(
        target_industries=["Technology"],
        geographic_focus=["Mumbai"],
        target_company_size="50-200",
    )


@pytest.fixture()
def empty_profile() -> BusinessProfile:
    """Profile with no targeting constraints — neutral fallback paths."""
    return BusinessProfile()


@pytest.fixture()
def rules() -> ScoringRules:
    return ScoringRules(min_score=60)


@pytest.fixture()
def perfect_lead() -> Lead:
    """Lead that satisfies every sub-score component fully."""
    return Lead(
        company_name="Acme Corp",
        phone="+919876543210",
        email="ceo@acme.com",
        industry="Technology",
        website="https://acme.com",
        linkedin_url="https://linkedin.com/company/acme",
        contact_person="Jane Doe",
        city="Mumbai",
        company_size="50-200",
        email_valid=True,
        phone_valid=True,
        website_active=True,
    )


# ---------------------------------------------------------------------------
# calculate_lead_score — Req 17.1
# ---------------------------------------------------------------------------


class TestCalculateLeadScore:
    def test_returns_int(self, perfect_lead, full_profile, rules):
        """Req 17.1: score is an integer."""
        score = calculate_lead_score(perfect_lead, full_profile, rules)
        assert isinstance(score, int)

    def test_perfect_lead_scores_100(self, perfect_lead, full_profile, rules):
        """All components maxed → 100."""
        assert calculate_lead_score(perfect_lead, full_profile, rules) == 100

    def test_score_clamped_at_zero(self, full_profile, rules):
        """Empty lead cannot score below 0."""
        empty = Lead()
        score = calculate_lead_score(empty, full_profile, rules)
        assert score >= 0

    def test_score_clamped_at_100(self, perfect_lead, full_profile, rules):
        """Score cannot exceed 100."""
        assert calculate_lead_score(perfect_lead, full_profile, rules) <= 100

    # Data completeness (Req 17.2) ----------------------------------------

    def test_completeness_all_required_fields(self, full_profile, rules):
        """Required-only lead gets non-zero completeness contribution."""
        lead = Lead(
            company_name="A", phone="+91", email="a@b.com", industry="Tech"
        )
        score = calculate_lead_score(lead, full_profile, rules)
        # 25 * (1*0.7 + 0*0.3) = 17.5 → 17 from completeness
        assert score >= 17

    def test_completeness_increases_with_optional_fields(self, rules):
        """Adding optional fields raises the score."""
        profile = BusinessProfile()  # neutral profile
        base = Lead(company_name="A", phone="+91", email="a@b.com", industry="X")
        richer = Lead(
            company_name="A",
            phone="+91",
            email="a@b.com",
            industry="X",
            website="https://a.com",
            linkedin_url="https://li.com",
            contact_person="Bob",
            city="Delhi",
        )
        assert calculate_lead_score(richer, profile, rules) > calculate_lead_score(
            base, profile, rules
        )

    # Target match (Req 17.3) ---------------------------------------------

    def test_industry_match_raises_score(self, full_profile, rules):
        """Matching industry increases score over a non-matching one."""
        matched = Lead(
            company_name="A",
            phone="+91",
            email="a@b.com",
            industry="Technology",
        )
        unmatched = Lead(
            company_name="A",
            phone="+91",
            email="a@b.com",
            industry="Agriculture",
        )
        assert calculate_lead_score(matched, full_profile, rules) > calculate_lead_score(
            unmatched, full_profile, rules
        )

    def test_location_match_raises_score(self, rules):
        """Matching city increases score over a non-matching city."""
        profile = BusinessProfile(geographic_focus=["Mumbai"])
        in_city = Lead(company_name="A", phone="+91", email="a@b.com", industry="X", city="Mumbai")
        out_city = Lead(company_name="A", phone="+91", email="a@b.com", industry="X", city="Delhi")
        assert calculate_lead_score(in_city, profile, rules) > calculate_lead_score(
            out_city, profile, rules
        )

    def test_empty_profile_uses_neutral_fallback(self, empty_profile, rules):
        """When no targeting is set, partial credit (0.5) prevents zero target score."""
        lead = Lead(company_name="A", phone="+91", email="a@b.com", industry="X")
        score = calculate_lead_score(lead, empty_profile, rules)
        # Neutral target contribution: 35 * (0.5*0.5 + 0.5*0.3 + 0.5*0.2) = 17.5
        assert score >= 17

    # Reachability (Req 17.4) ---------------------------------------------

    def test_valid_email_adds_10_points(self, rules):
        """email_valid=True contributes 10 reachability points."""
        profile = BusinessProfile()
        without = Lead(company_name="A", phone="+91", email="a@b.com", industry="X")
        with_email = Lead(
            company_name="A",
            phone="+91",
            email="a@b.com",
            industry="X",
            email_valid=True,
        )
        diff = calculate_lead_score(with_email, profile, rules) - calculate_lead_score(
            without, profile, rules
        )
        assert diff == 10

    def test_valid_phone_adds_10_points(self, rules):
        """phone_valid=True contributes 10 reachability points."""
        profile = BusinessProfile()
        without = Lead(company_name="A", phone="+91", email="a@b.com", industry="X")
        with_phone = Lead(
            company_name="A",
            phone="+91",
            email="a@b.com",
            industry="X",
            phone_valid=True,
        )
        diff = calculate_lead_score(with_phone, profile, rules) - calculate_lead_score(
            without, profile, rules
        )
        assert diff == 10

    def test_active_website_adds_5_points(self, rules):
        """website_active=True contributes 5 reachability points."""
        profile = BusinessProfile()
        without = Lead(company_name="A", phone="+91", email="a@b.com", industry="X")
        with_web = Lead(
            company_name="A",
            phone="+91",
            email="a@b.com",
            industry="X",
            website_active=True,
        )
        diff = calculate_lead_score(with_web, profile, rules) - calculate_lead_score(
            without, profile, rules
        )
        assert diff == 5

    # Recency (Req 17.5) --------------------------------------------------

    def test_recency_always_contributes_15(self, empty_profile, rules):
        """Recency is always 15 (scraped data assumed fresh)."""
        # A lead with no other points scores exactly 15 from recency when
        # the profile is neutral (target gives 17.5 ≈ 17 pts).
        # We verify by confirming score with zero completeness and no
        # reachability is at least 15.
        no_data = Lead()  # all None, no reachability flags
        score = calculate_lead_score(no_data, empty_profile, rules)
        # Recency(15) + neutral target(17.5 → ~17) = 32+ expected
        assert score >= 15


# ---------------------------------------------------------------------------
# assign_lead_tier — Req 17.6–17.8
# ---------------------------------------------------------------------------


class TestAssignLeadTier:
    @pytest.mark.parametrize("score", [80, 85, 95, 100])
    def test_hot_tier_at_80_plus(self, score):
        """Req 17.6: score >= 80 → 'hot'."""
        assert assign_lead_tier(score) == "hot"

    @pytest.mark.parametrize("score", [60, 65, 70, 79])
    def test_warm_tier_60_to_79(self, score):
        """Req 17.7: 60 <= score <= 79 → 'warm'."""
        assert assign_lead_tier(score) == "warm"

    @pytest.mark.parametrize("score", [0, 30, 59])
    def test_cold_tier_below_60(self, score):
        """Req 17.8: score < 60 → 'cold'."""
        assert assign_lead_tier(score) == "cold"

    def test_exact_boundary_80_is_hot(self):
        assert assign_lead_tier(80) == "hot"

    def test_exact_boundary_79_is_warm(self):
        assert assign_lead_tier(79) == "warm"

    def test_exact_boundary_60_is_warm(self):
        assert assign_lead_tier(60) == "warm"

    def test_exact_boundary_59_is_cold(self):
        assert assign_lead_tier(59) == "cold"


# ---------------------------------------------------------------------------
# filter_leads_by_threshold — Req 17.9
# ---------------------------------------------------------------------------


class TestFilterLeadsByThreshold:
    def _make(self, score: int) -> dict:
        return {"score": score, "id": str(score)}

    def test_keeps_leads_at_or_above_threshold(self):
        """Req 17.9: leads meeting min_score are kept."""
        leads = [self._make(60), self._make(80), self._make(100)]
        result = filter_leads_by_threshold(leads, min_score=60)
        assert len(result) == 3

    def test_removes_leads_below_threshold(self):
        """Req 17.9: leads below min_score are dropped."""
        leads = [self._make(59), self._make(30), self._make(0)]
        result = filter_leads_by_threshold(leads, min_score=60)
        assert result == []

    def test_mixed_batch_filtered_correctly(self):
        leads = [self._make(80), self._make(55), self._make(65), self._make(40)]
        result = filter_leads_by_threshold(leads, min_score=60)
        kept_scores = [l["score"] for l in result]
        assert kept_scores == [80, 65]

    def test_empty_list_returns_empty(self):
        assert filter_leads_by_threshold([], min_score=60) == []

    def test_accepts_object_with_score_attr(self):
        class FakeLead:
            def __init__(self, score):
                self.score = score

        leads = [FakeLead(70), FakeLead(50)]
        result = filter_leads_by_threshold(leads, min_score=60)
        assert len(result) == 1
        assert result[0].score == 70

    def test_drops_lead_missing_score_field(self):
        leads = [{"id": "no-score"}, {"score": 70, "id": "has-score"}]
        result = filter_leads_by_threshold(leads, min_score=60)
        assert len(result) == 1
        assert result[0]["score"] == 70
