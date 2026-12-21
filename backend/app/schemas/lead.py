"""Pydantic schemas for lead generation endpoints.

Requirements covered: 10.1–10.10, 19.1
"""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

PIPELINE_STAGES = (
    "new",
    "contacted",
    "qualified",
    "proposal",
    "negotiation",
    "won",
    "lost",
    "archived",
)
PipelineStage = Literal[
    "new",
    "contacted",
    "qualified",
    "proposal",
    "negotiation",
    "won",
    "lost",
    "archived",
]
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class LeadGenSettings(BaseModel):
    """Lead generation configuration supplied by the user (Req 10.1–10.9).

    All fields mirror the UI controls in the Lead Generation Settings dialog.
    """

    target_count: int = Field(
        100,
        ge=50,
        le=200,
        description="Target number of leads to generate (50–200).",
    )
    schedule_type: str = Field(
        "manual",
        pattern="^(manual|daily|weekly)$",
        description="Run timing: 'manual' (immediately), 'daily', or 'weekly'.",
    )
    schedule_time: Optional[str] = Field(
        None,
        description="HH:MM time for scheduled runs (required when schedule_type != 'manual').",
    )
    schedule_day: Optional[str] = Field(
        None,
        description=(
            "Day of week for weekly schedule (e.g. 'monday'). "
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


class LeadGenRequest(BaseModel):
    """Body for POST /api/v1/leads/generate (Req 10.10)."""

    business_id: str = Field(description="UUID of the business to generate leads for.")
    settings: LeadGenSettings = Field(
        default_factory=LeadGenSettings,
        description="Lead generation configuration.",
    )


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class LeadGenResponse(BaseModel):
    """Response body for POST /api/v1/leads/generate (Req 10.10, 19.1)."""

    job_id: str = Field(description="Celery job ID; use to poll /api/v1/jobs/:id/status.")
    business_id: str = Field(description="UUID of the business.")
    estimated_cost: float = Field(description="Estimated cost in USD for this batch.")
    estimated_leads: int = Field(description="Estimated number of leads that will be generated.")
    schedule_type: str = Field(description="Schedule type as submitted.")


class LeadUpdateRequest(BaseModel):
    """Partial update body for PATCH /api/v1/leads/{lead_id} (Req 21.4, 21.6, 21.7, 21.9)."""

    company_name: Optional[str] = Field(None, min_length=1, max_length=255)
    contact_person_name: Optional[str] = Field(None, max_length=255)
    email: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    website: Optional[str] = Field(None, max_length=500)
    linkedin_url: Optional[str] = Field(None, max_length=500)
    facebook_url: Optional[str] = Field(None, max_length=500)
    instagram_handle: Optional[str] = Field(None, max_length=100)
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    country: Optional[str] = Field(None, max_length=100)
    industry: Optional[str] = Field(None, max_length=100)
    company_size: Optional[str] = Field(None, max_length=50)
    annual_revenue_estimate: Optional[str] = Field(None, max_length=50)
    pipeline_stage: Optional[PipelineStage] = None
    notes: Optional[str] = Field(None, max_length=10000)

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            stripped = value.strip()
            if not stripped:
                raise ValueError("company_name cannot be blank")
            return stripped
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            stripped = value.strip()
            if stripped and not _EMAIL_RE.match(stripped):
                raise ValueError("Invalid email address format")
            return stripped or None
        return value

    @field_validator("website", "linkedin_url", "facebook_url")
    @classmethod
    def validate_url(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            stripped = value.strip()
            if stripped and not _URL_RE.match(stripped):
                raise ValueError("URL must start with http:// or https://")
            return stripped or None
        return value


class LeadBulkUpdateRequest(BaseModel):
    """Bulk update body for PATCH /api/v1/leads/bulk (Req 22.3, 22.4, 22.6)."""

    business_id: str = Field(description="UUID of the business owning the leads.")
    lead_ids: list[str] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Up to 100 lead UUIDs to update.",
    )
    action: Literal["change_stage", "assign_user", "add_tag"]
    pipeline_stage: Optional[PipelineStage] = None
    assigned_to: Optional[str] = Field(None, min_length=1, max_length=128)
    tag: Optional[str] = Field(None, min_length=1, max_length=50)

    @model_validator(mode="after")
    def validate_action_payload(self) -> "LeadBulkUpdateRequest":
        if self.action == "change_stage" and not self.pipeline_stage:
            raise ValueError("pipeline_stage is required for change_stage action")
        if self.action == "assign_user" and not (self.assigned_to and self.assigned_to.strip()):
            raise ValueError("assigned_to is required for assign_user action")
        if self.action == "add_tag" and not (self.tag and self.tag.strip()):
            raise ValueError("tag is required for add_tag action")
        return self


# ---------------------------------------------------------------------------
# Validation schema (Req 16.1–16.9)
# Re-exported here so API layers can import from schemas.lead
# ---------------------------------------------------------------------------

from app.services.validation_service import LeadValidation  # noqa: F401, E402
