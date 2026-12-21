"""Pydantic schemas for business onboarding endpoints"""

import re
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, field_validator


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class BusinessCreate(BaseModel):
    """Body for POST /api/v1/businesses (Req 3.1–3.5)"""

    workspace_id: str
    company_name: str
    industry: str
    target_customer: str
    offerings: str
    website_url: Optional[str] = None
    company_size: Optional[str] = None
    geographic_focus: list[str] = []
    additional_context: Optional[str] = None
    document_urls: list[str] = []

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, value: str) -> str:
        """Requirement 3.3: business name must be 2–100 characters."""
        length = len(value)
        if length < 2:
            raise ValueError(
                "Business name must be at least 2 characters long"
            )
        if length > 100:
            raise ValueError(
                "Business name must be at most 100 characters long"
            )
        return value

    @field_validator("target_customer")
    @classmethod
    def validate_target_customer(cls, value: str) -> str:
        """Requirement 3.4: target customer description must be 50–500 characters."""
        length = len(value)
        if length < 50:
            raise ValueError(
                "Target customer description must be at least 50 characters long"
            )
        if length > 500:
            raise ValueError(
                "Target customer description must be at most 500 characters long"
            )
        return value

    @field_validator("offerings")
    @classmethod
    def validate_offerings(cls, value: str) -> str:
        """Requirement 3.4: offerings description must be 50–500 characters."""
        length = len(value)
        if length < 50:
            raise ValueError(
                "Offerings description must be at least 50 characters long"
            )
        if length > 500:
            raise ValueError(
                "Offerings description must be at most 500 characters long"
            )
        return value

    @field_validator("website_url")
    @classmethod
    def validate_website_url(cls, value: Optional[str]) -> Optional[str]:
        """Requirement 3.5: website URL must be a valid URL format when provided."""
        if value is None:
            return value
        value = value.strip()
        if not value:
            return None
        # Must start with http:// or https://
        url_pattern = re.compile(
            r'^https?://'                    # scheme
            r'(?:[A-Za-z0-9\-._~!$&\'()*+,;=:@]+'  # user info (optional)
            r'|%[0-9A-Fa-f]{2})*'
            r'(?:[A-Za-z0-9\-._~!$&\'()*+,;=:]'    # host
            r'|%[0-9A-Fa-f]{2})+'
            r'(?::\d+)?'                     # optional port
            r'(?:/[^\s]*)?$',                # optional path
            re.IGNORECASE,
        )
        if not url_pattern.match(value):
            raise ValueError(
                "website_url must be a valid URL starting with http:// or https://"
            )
        return value


class BusinessUpdate(BaseModel):
    """Body for PATCH /api/v1/businesses/:id — all fields optional."""

    company_name: Optional[str] = None
    industry: Optional[str] = None
    target_customer: Optional[str] = None
    offerings: Optional[str] = None
    website_url: Optional[str] = None
    company_size: Optional[str] = None
    geographic_focus: Optional[list[str]] = None
    additional_context: Optional[str] = None
    document_urls: Optional[list[str]] = None

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        length = len(value)
        if length < 2:
            raise ValueError("Business name must be at least 2 characters long")
        if length > 100:
            raise ValueError("Business name must be at most 100 characters long")
        return value

    @field_validator("target_customer")
    @classmethod
    def validate_target_customer(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        length = len(value)
        if length < 50:
            raise ValueError("Target customer description must be at least 50 characters long")
        if length > 500:
            raise ValueError("Target customer description must be at most 500 characters long")
        return value

    @field_validator("offerings")
    @classmethod
    def validate_offerings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        length = len(value)
        if length < 50:
            raise ValueError("Offerings description must be at least 50 characters long")
        if length > 500:
            raise ValueError("Offerings description must be at most 500 characters long")
        return value

    @field_validator("website_url")
    @classmethod
    def validate_website_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        if not value:
            return None
        url_pattern = re.compile(
            r'^https?://'
            r'(?:[A-Za-z0-9\-._~!$&\'()*+,;=:@]+'
            r'|%[0-9A-Fa-f]{2})*'
            r'(?:[A-Za-z0-9\-._~!$&\'()*+,;=:]'
            r'|%[0-9A-Fa-f]{2})+'
            r'(?::\d+)?'
            r'(?:/[^\s]*)?$',
            re.IGNORECASE,
        )
        if not url_pattern.match(value):
            raise ValueError("website_url must be a valid URL starting with http:// or https://")
        return value


# ---------------------------------------------------------------------------
# Follow-up question schemas (Req 7.1–7.8)
# ---------------------------------------------------------------------------

class FollowUpQuestion(BaseModel):
    """A single follow-up question generated for a business profile."""

    field_name: str
    question: str
    field_type: str  # 'text', 'textarea', 'select'
    is_mandatory: bool
    options: Optional[list[str]] = None
    hint: Optional[str] = None


class FollowUpQuestionsResponse(BaseModel):
    """Response body for GET /api/v1/businesses/:id/follow-up."""

    business_id: str
    needs_follow_up: bool
    reason: str  # 'low_quality_score' | 'missing_critical_fields' | 'both' | 'none'
    questions: list[FollowUpQuestion]


class FollowUpAnswersRequest(BaseModel):
    """Request body for POST /api/v1/businesses/:id/follow-up."""

    answers: dict[str, str]  # field_name -> answer


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class BusinessResponse(BaseModel):
    """Full business object returned in API responses."""

    id: str
    workspace_id: str
    company_name: str
    industry: Optional[str] = None
    # Form-supplied fields
    target_customer: Optional[str] = None
    offerings: Optional[str] = None
    website_url: Optional[str] = None
    company_size: Optional[str] = None
    geographic_focus: Optional[list[str]] = None
    additional_context: Optional[str] = None
    document_urls: Optional[list[str]] = None
    # Enrichment-populated fields
    sub_industry: Optional[str] = None
    linkedin_url: Optional[str] = None
    social_urls: Optional[Any] = None
    primary_offerings: Optional[Any] = None
    value_proposition: Optional[str] = None
    pricing_model: Optional[Any] = None
    customer_type: Optional[str] = None
    target_industries: Optional[Any] = None
    target_demographics: Optional[Any] = None
    customer_pain_points: Optional[Any] = None
    current_lead_sources: Optional[Any] = None
    ideal_lead_profile: Optional[str] = None
    monthly_lead_target: Optional[int] = None
    competitors: Optional[Any] = None
    unique_selling_points: Optional[Any] = None
    tone_of_voice: Optional[str] = None
    # Status & scoring
    enrichment_status: str = "pending"
    quality_score: Optional[int] = None
    confidence_scores: Optional[Any] = None
    follow_up_completed: bool = False
    # Timestamps
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    enriched_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
