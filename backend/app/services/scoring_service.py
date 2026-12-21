"""Lead quality scoring service.

Calculates a 0–100 quality score for scraped leads using a weighted formula,
assigns a tier label, and filters leads below a minimum threshold.

Requirements covered: 17.1–17.9
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Score weight constants (Req 17.1–17.5)
# ---------------------------------------------------------------------------

_WEIGHT_COMPLETENESS: float = 25.0   # Req 17.2
_WEIGHT_TARGET_MATCH: float = 35.0   # Req 17.3
_WEIGHT_REACHABILITY: float = 25.0   # Req 17.4
_WEIGHT_RECENCY: float = 15.0        # Req 17.5

# Sub-weights for data completeness component
_COMPLETENESS_REQUIRED_WEIGHT: float = 0.7
_COMPLETENESS_OPTIONAL_WEIGHT: float = 0.3

# Sub-weights for target match component
_TARGET_INDUSTRY_WEIGHT: float = 0.5
_TARGET_LOCATION_WEIGHT: float = 0.3
_TARGET_SIZE_WEIGHT: float = 0.2

# Reachability point allocations (must sum to _WEIGHT_REACHABILITY)
_REACHABILITY_EMAIL_POINTS: float = 10.0
_REACHABILITY_PHONE_POINTS: float = 10.0
_REACHABILITY_WEBSITE_POINTS: float = 5.0

# Tier thresholds (Req 17.6–17.8)
_TIER_HOT_MIN: int = 80
_TIER_WARM_MIN: int = 60


# ---------------------------------------------------------------------------
# Input dataclasses
# ---------------------------------------------------------------------------


@dataclass
class Lead:
    """Represents a scraped lead record for scoring.

    Fields map 1-to-1 to the ``leads`` table columns that the scoring formula
    consumes.  Extra columns on the actual DB row are ignored.
    """

    # Required fields (data completeness)
    company_name: str | None = None
    phone: str | None = None
    email: str | None = None
    industry: str | None = None

    # Optional enrichment fields (data completeness)
    website: str | None = None
    linkedin_url: str | None = None
    contact_person: str | None = None
    city: str | None = None

    # Targeting fields
    company_size: str | None = None

    # Reachability flags (populated by validation_service)
    email_valid: bool = False
    phone_valid: bool = False
    website_active: bool = False


@dataclass
class BusinessProfile:
    """Subset of business fields consumed by the scoring formula.

    Sourced from the ``businesses`` table / BusinessResponse schema.
    """

    target_industries: list[str] = field(default_factory=list)
    geographic_focus: list[str] = field(default_factory=list)
    target_company_size: str | None = None


@dataclass
class ScoringRules:
    """Runtime configuration for the scoring pipeline.

    ``min_score`` drives Req 17.9 (filter threshold).
    """

    min_score: int = 60


# ---------------------------------------------------------------------------
# Score helpers
# ---------------------------------------------------------------------------


def _score_completeness(lead: Lead) -> float:
    """Return the data completeness component (0–25). Req 17.2."""
    required_fields = ["company_name", "phone", "email", "industry"]
    optional_fields = ["website", "linkedin_url", "contact_person", "city"]

    required_filled = sum(
        1 for f in required_fields if getattr(lead, f, None)
    )
    optional_filled = sum(
        1 for f in optional_fields if getattr(lead, f, None)
    )

    required_ratio = required_filled / len(required_fields)
    optional_ratio = optional_filled / len(optional_fields)

    return (
        required_ratio * _COMPLETENESS_REQUIRED_WEIGHT
        + optional_ratio * _COMPLETENESS_OPTIONAL_WEIGHT
    ) * _WEIGHT_COMPLETENESS


def _score_target_match(lead: Lead, profile: BusinessProfile) -> float:
    """Return the target match component (0–35). Req 17.3.

    When a profile criterion is not configured (empty list / None), falls back
    to a neutral 0.5 to avoid penalising leads for incomplete profiles.
    """
    if profile.target_industries:
        industry_match = float(
            bool(lead.industry and lead.industry in profile.target_industries)
        )
    else:
        industry_match = 0.5

    if profile.geographic_focus:
        location_match = float(
            bool(lead.city and lead.city in profile.geographic_focus)
        )
    else:
        location_match = 0.5

    if profile.target_company_size:
        size_match = float(lead.company_size == profile.target_company_size)
    else:
        size_match = 0.5

    return (
        industry_match * _TARGET_INDUSTRY_WEIGHT
        + location_match * _TARGET_LOCATION_WEIGHT
        + size_match * _TARGET_SIZE_WEIGHT
    ) * _WEIGHT_TARGET_MATCH


def _score_reachability(lead: Lead) -> float:
    """Return the reachability component (0–25). Req 17.4."""
    email_pts = _REACHABILITY_EMAIL_POINTS if lead.email_valid else 0.0
    phone_pts = _REACHABILITY_PHONE_POINTS if lead.phone_valid else 0.0
    website_pts = _REACHABILITY_WEBSITE_POINTS if lead.website_active else 0.0
    return email_pts + phone_pts + website_pts


def _score_recency() -> float:
    """Return the recency component (always 15). Req 17.5.

    Scraped data is assumed to be fresh at collection time, so the full
    recency budget is awarded unconditionally.
    """
    return _WEIGHT_RECENCY


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def calculate_lead_score(
    lead: Lead,
    profile: BusinessProfile,
    rules: ScoringRules,
) -> int:
    """Calculate a 0–100 quality score for a lead. Req 17.1.

    Scoring formula
    ---------------
    - Data completeness: 25 points (Req 17.2)
    - Target match:      35 points (Req 17.3)
    - Reachability:      25 points (Req 17.4)
    - Recency:           15 points (Req 17.5)

    Parameters
    ----------
    lead:
        The lead to score.
    profile:
        The owning business's targeting preferences.
    rules:
        Scoring configuration (currently carries the min_score threshold).

    Returns
    -------
    int
        Score clamped to [0, 100].
    """
    total = (
        _score_completeness(lead)
        + _score_target_match(lead, profile)
        + _score_reachability(lead)
        + _score_recency()
    )
    score = int(min(100, max(0, total)))
    logger.debug(
        "Lead scored: company=%s score=%d",
        lead.company_name or "<unknown>",
        score,
    )
    return score


def assign_lead_tier(score: int) -> str:
    """Map a numeric score to a tier label. Req 17.6–17.8.

    Parameters
    ----------
    score:
        Integer score in [0, 100].

    Returns
    -------
    str
        ``"hot"``  when score >= 80  (Req 17.6)
        ``"warm"`` when score >= 60  (Req 17.7)
        ``"cold"`` when score <  60  (Req 17.8)
    """
    if score >= _TIER_HOT_MIN:
        return "hot"
    if score >= _TIER_WARM_MIN:
        return "warm"
    return "cold"


def filter_leads_by_threshold(
    leads: list[Any],
    min_score: int,
) -> list[Any]:
    """Remove leads whose ``score`` attribute falls below *min_score*. Req 17.9.

    Accepts a list of objects or dicts, each expected to carry a ``score``
    field (integer).  Items missing the field are dropped with a warning.

    Parameters
    ----------
    leads:
        Collection of scored lead objects or dicts.
    min_score:
        Minimum acceptable score (inclusive).

    Returns
    -------
    list
        Filtered list preserving the original order.
    """
    accepted: list[Any] = []
    for lead in leads:
        if isinstance(lead, dict):
            score = lead.get("score")
        else:
            score = getattr(lead, "score", None)

        if score is None:
            logger.warning(
                "Lead missing 'score' field; dropping from batch. lead=%r", lead
            )
            continue

        if score >= min_score:
            accepted.append(lead)
        else:
            logger.debug(
                "Lead filtered out: score=%d < min_score=%d", score, min_score
            )

    logger.info(
        "filter_leads_by_threshold: kept %d / %d leads (min_score=%d)",
        len(accepted),
        len(leads),
        min_score,
    )
    return accepted
