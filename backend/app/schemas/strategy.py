"""Public API schemas for lead generation strategy endpoints.

These schemas are intentionally separate from the internal Pydantic models in
``llm_service.py`` so that the API surface can evolve independently of the
service-layer models.

Requirements covered: 9.1–9.6, 25.1–25.7
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class LeadGenSettingsRequest(BaseModel):
    """Body for POST /api/v1/leads/generate (Req 10.1–10.10)."""

    business_id: str = Field(description="UUID of the business profile to generate leads for.")

    target_count: int = Field(
        100,
        ge=50,
        le=200,
        description="Target number of leads to generate (50, 100, or 200).",
    )
    schedule_type: str = Field(
        "manual",
        pattern="^(manual|daily|weekly)$",
        description="When to run: 'manual' (now), 'daily', or 'weekly'.",
    )
    schedule_time: Optional[str] = Field(
        None,
        description="HH:MM time for scheduled runs (required when schedule_type != 'manual').",
    )
    schedule_day: Optional[str] = Field(
        None,
        description=(
            "Day of week for weekly schedule, e.g. 'monday'.  "
            "Required when schedule_type == 'weekly'."
        ),
    )

    geographic_filters: list[str] = Field(
        default_factory=list,
        description="Locations to restrict lead search (city or state names).",
    )
    industry_inclusions: list[str] = Field(
        default_factory=list,
        description="Industries to include; empty means all.",
    )
    industry_exclusions: list[str] = Field(
        default_factory=list,
        description="Industries to explicitly exclude.",
    )

    minimum_score: int = Field(
        60,
        ge=40,
        le=100,
        description="Minimum quality score threshold for lead acceptance.",
    )
    require_email: bool = Field(True, description="Only accept leads with a valid email.")
    require_phone: bool = Field(True, description="Only accept leads with a valid phone number.")
    require_linkedin: bool = Field(False, description="Only accept leads with a LinkedIn URL.")


# ---------------------------------------------------------------------------
# Nested response schemas
# ---------------------------------------------------------------------------


class SearchQueryResponse(BaseModel):
    """A single search query returned as part of the strategy response."""

    source: str = Field(description="Data source: google_maps, justdial, indiamart, linkedin.")
    query: str = Field(description="Search string.")
    location: Optional[str] = Field(None, description="Location scope.")
    priority: int = Field(description="Priority 1–5 (5 = highest).")


class LeadSchemaResponse(BaseModel):
    """Required and optional lead fields for this strategy."""

    required_fields: list[str]
    optional_fields: list[str]


class ScoringCriteriaResponse(BaseModel):
    """Scoring dimension weights for this strategy."""

    data_completeness: float
    target_match: float
    reachability: float
    recency: float


class QualityRulesResponse(BaseModel):
    """Quality rules for this strategy."""

    required_fields: list[str]
    minimum_score: int
    scoring_weights: dict[str, float]


# ---------------------------------------------------------------------------
# Top-level response schemas
# ---------------------------------------------------------------------------


class LeadGenStrategyResponse(BaseModel):
    """Response body for GET /api/v1/businesses/:id/strategy (Req 9.6).

    Returned to the frontend to populate the Lead Generation Settings dialog
    before the user starts a generation job.
    """

    business_id: str
    search_queries: list[SearchQueryResponse]
    lead_schema: LeadSchemaResponse
    quality_rules: QualityRulesResponse
    scoring_criteria: ScoringCriteriaResponse
    minimum_quality_threshold: int
    rationale: Optional[str] = Field(
        None,
        description="Human-readable explanation of the strategy choices.",
    )


class LeadGenJobResponse(BaseModel):
    """Response body for POST /api/v1/leads/generate."""

    job_id: str = Field(description="Celery job ID; use to poll /api/v1/jobs/:id/status.")
    business_id: str
    estimated_cost: float = Field(description="Estimated cost in USD for this batch.")
    estimated_leads: int = Field(description="Estimated number of leads that will be generated.")
    schedule_type: str
