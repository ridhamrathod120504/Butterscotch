"""LLM Service — structured data extraction, follow-up questions, and lead
generation strategy using the OpenAI API.

Requirements covered: 6.1 – 6.12

Key responsibilities:
  • Aggregate scraped content from all sources into a single prompt (Req 6.1).
  • Use ``gpt-4o-mini`` via the ``instructor`` library for type-safe, structured
    output (Req 6.2).
  • Extract all required BusinessProfile fields (Req 6.3–6.7).
  • Assign per-field confidence scores 0–100 and an overall quality_score
    (Req 6.8, 6.9).
  • Set missing fields to None (Req 6.10).
  • Enforce a 60-second timeout; return partial results on timeout (Req 6.11).
  • Limit input to 50 000 tokens, summarising content that exceeds the budget
    (Req 6.12).

Stubs for future tasks:
  • ``generate_follow_up_questions()`` — task 2.12
  • ``generate_lead_strategy()``       — task 3.1
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

import tiktoken
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

try:
    import instructor
    _INSTRUCTOR_AVAILABLE = True
except ImportError:
    _INSTRUCTOR_AVAILABLE = False

from app.config import settings
from app.services.cost_service import CostTracker

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MODEL = "gpt-4o-mini"
MAX_INPUT_TOKENS = 50_000          # Req 6.12
EXTRACTION_TIMEOUT_SECONDS = 60.0  # Req 6.11

# Tiktoken encoding used by GPT-4o-mini / GPT-4o
_ENCODING_NAME = "cl100k_base"

# Fields whose absence or low confidence triggers a mandatory follow-up (Req 7.2).
CRITICAL_FIELDS: set[str] = {
    "company_name",
    "industry",
    "primary_offerings",
    "customer_type",
    "ideal_lead_profile",
}

# Quality score threshold below which follow-up is triggered (Req 7.1).
FOLLOW_UP_QUALITY_THRESHOLD = 75

# Confidence threshold below which a critical field is considered missing (Req 7.2).
CRITICAL_FIELD_CONFIDENCE_THRESHOLD = 70

# Weights for quality_score calculation (must sum to 1.0).
# Critical fields carry more weight (Req 6.9).
_FIELD_WEIGHTS: dict[str, float] = {
    "company_name":        0.15,
    "industry":            0.10,
    "primary_offerings":   0.15,
    "customer_type":       0.10,
    "ideal_lead_profile":  0.15,
    "sub_industry":        0.05,
    "value_proposition":   0.05,
    "target_industries":   0.07,
    "customer_pain_points": 0.07,
    "competitors":         0.04,
    "unique_selling_points": 0.04,
    "tone_of_voice":       0.03,
}


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class PricingModel(BaseModel):
    """Structured pricing information extracted from business content."""

    model_type: Optional[str] = Field(
        None,
        description=(
            "Pricing model type, e.g. 'subscription', 'one-time', 'freemium', "
            "'usage-based', 'custom'."
        ),
    )
    price_range: Optional[str] = Field(
        None,
        description="Indicative price range, e.g. '₹5 000–₹20 000/month'.",
    )
    free_tier: Optional[bool] = Field(
        None,
        description="Whether a free tier or trial is offered.",
    )
    details: Optional[str] = Field(
        None,
        description="Any additional pricing details.",
    )


class BusinessProfile(BaseModel):
    """Structured business profile extracted by the LLM.

    All enrichment-derived fields are Optional with None defaults so that
    missing data is represented cleanly (Req 6.10).

    ``confidence_scores`` maps each extractable field name to an integer
    0–100 representing the LLM's confidence in the extracted value
    (Req 6.8).  ``quality_score`` is the overall weighted average
    (Req 6.9).
    """

    # ----- Core identity -----
    company_name: Optional[str] = Field(
        None,
        description="Official registered name of the company.",
    )
    industry: Optional[str] = Field(
        None,
        description="Primary industry sector, e.g. 'Information Technology'.",
    )
    sub_industry: Optional[str] = Field(
        None,
        description="More specific sub-industry, e.g. 'SaaS', 'FinTech'.",
    )
    company_size: Optional[str] = Field(
        None,
        description=(
            "Approximate headcount bucket, e.g. '1–10', '11–50', '51–200', "
            "'201–1000', '1000+'."
        ),
    )
    geographic_focus: Optional[list[str]] = Field(
        None,
        description="Cities, states, or countries the business primarily serves.",
    )

    # ----- URLs -----
    website_url: Optional[str] = Field(None, description="Company website URL.")
    linkedin_url: Optional[str] = Field(None, description="LinkedIn company page URL.")
    social_urls: Optional[dict[str, str]] = Field(
        None,
        description=(
            "Dict mapping platform name to URL, e.g. "
            "{'twitter': 'https://twitter.com/acme'}."
        ),
    )

    # ----- Offerings & value -----
    primary_offerings: Optional[list[str]] = Field(
        None,
        description="Array of main products or services offered by the company.",
    )
    value_proposition: Optional[str] = Field(
        None,
        description="Core value proposition in one or two sentences.",
    )
    pricing_model: Optional[PricingModel] = Field(
        None,
        description="Structured pricing information.",
    )

    # ----- Target customer -----
    customer_type: Optional[str] = Field(
        None,
        description="Primary customer type: 'B2B', 'B2C', or 'B2B2C'.",
    )
    target_industries: Optional[list[str]] = Field(
        None,
        description="Industries the business typically sells into.",
    )
    target_demographics: Optional[dict[str, Any]] = Field(
        None,
        description=(
            "Demographic attributes of the ideal customer, e.g. age range, "
            "job title, company size."
        ),
    )
    customer_pain_points: Optional[list[str]] = Field(
        None,
        description="Key problems the business solves for customers.",
    )

    # ----- Lead generation context -----
    current_lead_sources: Optional[list[str]] = Field(
        None,
        description="Current channels the business uses to acquire leads.",
    )
    ideal_lead_profile: Optional[str] = Field(
        None,
        description="Description of the ideal prospective customer.",
    )
    monthly_lead_target: Optional[int] = Field(
        None,
        description="Approximate number of new leads targeted per month.",
    )

    # ----- Competitive context -----
    competitors: Optional[list[str]] = Field(
        None,
        description="Known direct competitors.",
    )
    unique_selling_points: Optional[list[str]] = Field(
        None,
        description="Differentiators that set the business apart from competitors.",
    )
    tone_of_voice: Optional[str] = Field(
        None,
        description=(
            "Brand communication tone, e.g. 'professional', 'casual', "
            "'authoritative', 'friendly'."
        ),
    )

    # ----- Scoring metadata -----
    confidence_scores: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "Per-field confidence scores 0–100.  "
            "0 means the field could not be found; 100 means high certainty."
        ),
    )
    quality_score: Optional[int] = Field(
        None,
        description=(
            "Overall quality score 0–100 calculated as a weighted average of "
            "confidence scores for critical fields."
        ),
    )


# ---------------------------------------------------------------------------
# Follow-up question models (task 2.12)
# ---------------------------------------------------------------------------

class FollowUpQuestion(BaseModel):
    """A single follow-up question generated for a business profile."""

    field_name: str = Field(description="Name of the BusinessProfile field this addresses.")
    question: str = Field(description="Human-readable question text.")
    field_type: str = Field(
        "text",
        description="Input type: 'text', 'textarea', or 'select'.",
    )
    is_mandatory: bool = Field(
        False,
        description="True when this field is critical for lead generation.",
    )
    options: Optional[list[str]] = Field(
        None,
        description="Selectable options when field_type is 'select'.",
    )
    hint: Optional[str] = Field(None, description="Optional hint shown below the input.")


class _FollowUpQuestionsOutput(BaseModel):
    """Internal LLM output for follow-up question generation."""

    questions: list[FollowUpQuestion] = Field(
        default_factory=list,
        description="Up to 10 follow-up questions ordered by priority (critical first).",
    )


# ---------------------------------------------------------------------------
# Lead generation strategy models (task 3.1)
# ---------------------------------------------------------------------------

# Supported data source identifiers.
LEAD_SOURCES = ("google_maps", "justdial", "indiamart", "linkedin")

# Default scoring weights aligned with design doc (must sum to 1.0).
DEFAULT_SCORING_WEIGHTS: dict[str, float] = {
    "data_completeness": 0.25,
    "target_match":      0.35,
    "reachability":      0.25,
    "recency":           0.15,
}

# Minimum quality threshold by business type (default 60, premium 70+).
_DEFAULT_THRESHOLD = 60
_B2B_THRESHOLD = 65        # B2B leads need stronger target-match
_PREMIUM_THRESHOLD = 70    # Premium / high-ticket industries


class SearchQuery(BaseModel):
    """A single search query for a specific data source."""

    source: str = Field(
        description=(
            "Data source identifier — one of: 'google_maps', 'justdial', "
            "'indiamart', 'linkedin'."
        ),
    )
    query: str = Field(description="Search string to use on the data source.")
    location: Optional[str] = Field(
        None,
        description="Geographic location to scope the query (city, state, or country).",
    )
    priority: int = Field(
        1,
        ge=1,
        le=5,
        description=(
            "Relative priority 1–5 (5 = highest).  "
            "Higher-priority queries are executed first."
        ),
    )


class ScoringCriteria(BaseModel):
    """Weights for each scoring dimension (must sum to 1.0)."""

    data_completeness: float = Field(
        0.25,
        ge=0.0,
        le=1.0,
        description="Weight for data completeness (0–1).",
    )
    target_match: float = Field(
        0.35,
        ge=0.0,
        le=1.0,
        description="Weight for how well the lead matches the target profile (0–1).",
    )
    reachability: float = Field(
        0.25,
        ge=0.0,
        le=1.0,
        description="Weight for valid contact channels (email, phone, website) (0–1).",
    )
    recency: float = Field(
        0.15,
        ge=0.0,
        le=1.0,
        description="Weight for data freshness (0–1).",
    )


class QualityRules(BaseModel):
    """Validation and scoring rules for lead quality."""

    required_fields: list[str] = Field(
        default_factory=list,
        description="Fields that must be non-null for a lead to be accepted.",
    )
    minimum_score: int = Field(
        60,
        ge=40,
        le=100,
        description="Minimum quality score for lead acceptance (40–100).",
    )
    scoring_weights: dict[str, float] = Field(
        default_factory=lambda: dict(DEFAULT_SCORING_WEIGHTS),
        description=(
            "Per-dimension scoring weights.  "
            "Keys: 'data_completeness', 'target_match', 'reachability', 'recency'."
        ),
    )


class LeadSchema(BaseModel):
    """Defines which lead fields are required vs optional for this business."""

    required_fields: list[str] = Field(default_factory=list)
    optional_fields: list[str] = Field(default_factory=list)


class LeadGenStrategy(BaseModel):
    """Lead generation strategy generated from a BusinessProfile.

    Requirements covered: 9.1–9.6
    """

    search_queries: list[SearchQuery] = Field(
        default_factory=list,
        description=(
            "Ordered list of search queries for each data source.  "
            "Sources: google_maps, justdial, indiamart, linkedin."
        ),
    )
    lead_schema: LeadSchema = Field(
        default_factory=LeadSchema,
        description="Required and optional fields for each scraped lead.",
    )
    quality_rules: QualityRules = Field(
        default_factory=QualityRules,
        description="Validation rules and minimum score threshold.",
    )
    scoring_criteria: ScoringCriteria = Field(
        default_factory=ScoringCriteria,
        description="Weights for the four scoring dimensions.",
    )
    minimum_quality_threshold: int = Field(
        60,
        ge=40,
        le=100,
        description=(
            "Minimum quality score (0–100) a lead must achieve to be stored in the CRM.  "
            "Mirrors quality_rules.minimum_score for convenience."
        ),
    )
    rationale: Optional[str] = Field(
        None,
        description="Short human-readable explanation of why this strategy was chosen.",
    )


# ---------------------------------------------------------------------------
# Internal LLM output model for strategy generation
# ---------------------------------------------------------------------------

class _StrategySearchQuery(BaseModel):
    """LLM-generated search query entry (pre-validation)."""

    source: str = Field(description="One of: google_maps, justdial, indiamart, linkedin.")
    query: str = Field(description="Specific search query string.")
    location: Optional[str] = Field(None, description="Location scope.")
    priority: int = Field(3, ge=1, le=5)


class _LeadGenStrategyOutput(BaseModel):
    """Structured output returned by the LLM via instructor for strategy generation."""

    search_queries: list[_StrategySearchQuery] = Field(
        default_factory=list,
        description=(
            "2–4 search queries per data source (8–16 total).  "
            "Cover all four sources: google_maps, justdial, indiamart, linkedin."
        ),
    )
    required_lead_fields: list[str] = Field(
        default_factory=list,
        description=(
            "Lead fields that must be populated for a lead to be accepted.  "
            "Choose from: company_name, contact_person_name, email, phone, "
            "website, linkedin_url, city, industry, company_size."
        ),
    )
    optional_lead_fields: list[str] = Field(
        default_factory=list,
        description="Lead fields that improve quality but are not required.",
    )
    minimum_score: int = Field(
        60,
        ge=40,
        le=100,
        description="Minimum quality score for lead acceptance.",
    )
    data_completeness_weight: float = Field(0.25, ge=0.0, le=1.0)
    target_match_weight: float = Field(0.35, ge=0.0, le=1.0)
    reachability_weight: float = Field(0.25, ge=0.0, le=1.0)
    recency_weight: float = Field(0.15, ge=0.0, le=1.0)
    rationale: str = Field(
        description="1–2 sentence explanation of the strategy choices.",
    )


# ---------------------------------------------------------------------------
# Internal extraction schema (returned by instructor)
# ---------------------------------------------------------------------------

class _ExtractedBusinessData(BaseModel):
    """Internal model returned directly by the LLM via instructor.

    Mirrors BusinessProfile but includes per-field confidence alongside each
    value so the LLM can fill both in a single call.
    """

    company_name: Optional[str] = None
    company_name_confidence: int = Field(0, ge=0, le=100)

    industry: Optional[str] = None
    industry_confidence: int = Field(0, ge=0, le=100)

    sub_industry: Optional[str] = None
    sub_industry_confidence: int = Field(0, ge=0, le=100)

    company_size: Optional[str] = None
    company_size_confidence: int = Field(0, ge=0, le=100)

    geographic_focus: Optional[list[str]] = None
    geographic_focus_confidence: int = Field(0, ge=0, le=100)

    website_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    social_urls: Optional[dict[str, str]] = None

    primary_offerings: Optional[list[str]] = None
    primary_offerings_confidence: int = Field(0, ge=0, le=100)

    value_proposition: Optional[str] = None
    value_proposition_confidence: int = Field(0, ge=0, le=100)

    pricing_model: Optional[PricingModel] = None
    pricing_model_confidence: int = Field(0, ge=0, le=100)

    customer_type: Optional[str] = None
    customer_type_confidence: int = Field(0, ge=0, le=100)

    target_industries: Optional[list[str]] = None
    target_industries_confidence: int = Field(0, ge=0, le=100)

    target_demographics: Optional[dict[str, Any]] = None
    target_demographics_confidence: int = Field(0, ge=0, le=100)

    customer_pain_points: Optional[list[str]] = None
    customer_pain_points_confidence: int = Field(0, ge=0, le=100)

    current_lead_sources: Optional[list[str]] = None
    current_lead_sources_confidence: int = Field(0, ge=0, le=100)

    ideal_lead_profile: Optional[str] = None
    ideal_lead_profile_confidence: int = Field(0, ge=0, le=100)

    monthly_lead_target: Optional[int] = None
    monthly_lead_target_confidence: int = Field(0, ge=0, le=100)

    competitors: Optional[list[str]] = None
    competitors_confidence: int = Field(0, ge=0, le=100)

    unique_selling_points: Optional[list[str]] = None
    unique_selling_points_confidence: int = Field(0, ge=0, le=100)

    tone_of_voice: Optional[str] = None
    tone_of_voice_confidence: int = Field(0, ge=0, le=100)


# ---------------------------------------------------------------------------
# Token utilities
# ---------------------------------------------------------------------------

def _count_tokens(text: str) -> int:
    """Return the approximate token count for *text* using cl100k_base."""
    try:
        enc = tiktoken.get_encoding(_ENCODING_NAME)
        return len(enc.encode(text))
    except Exception:
        # Fallback: rough estimate (1 token ≈ 4 chars)
        return len(text) // 4


def _summarize_content(raw_content: dict[str, str], budget: int) -> dict[str, str]:
    """Trim source texts proportionally so their total fits within *budget* tokens.

    Each source is allocated tokens in proportion to its current share of the
    total.  Sources that are already within their budget are left untouched;
    sources that exceed it are truncated by character count (using the same
    4-char-per-token heuristic for speed).  (Req 6.12)
    """
    # Measure current sizes
    sizes: dict[str, int] = {
        source: _count_tokens(text)
        for source, text in raw_content.items()
        if text
    }
    total = sum(sizes.values())

    if total <= budget:
        return raw_content

    result: dict[str, str] = {}
    for source, text in raw_content.items():
        if not text:
            result[source] = text
            continue

        source_tokens = sizes[source]
        # Proportional share of the budget
        allowed_tokens = max(200, int(budget * source_tokens / total))

        if source_tokens <= allowed_tokens:
            result[source] = text
        else:
            # Truncate by estimated char count
            allowed_chars = allowed_tokens * 4
            result[source] = text[:allowed_chars] + "\n[... content truncated ...]"
            logger.debug(
                "Truncated source '%s' from ~%d to ~%d tokens",
                source,
                source_tokens,
                allowed_tokens,
            )

    return result


# ---------------------------------------------------------------------------
# Quality score computation
# ---------------------------------------------------------------------------

def _compute_quality_score(confidence_scores: dict[str, int]) -> int:
    """Return overall quality score 0–100 as a weighted average.

    Uses ``_FIELD_WEIGHTS`` for critical fields; unweighted fields contribute
    to a small residual bucket.  Result is clamped to [0, 100].  (Req 6.9)
    """
    weighted_sum = 0.0
    weighted_total = 0.0

    for field, weight in _FIELD_WEIGHTS.items():
        score = confidence_scores.get(field, 0)
        weighted_sum += score * weight
        weighted_total += weight

    # Any remaining weight is distributed equally over non-weighted fields
    remaining_fields = [
        f for f in confidence_scores if f not in _FIELD_WEIGHTS
    ]
    if remaining_fields:
        residual_weight = max(0.0, 1.0 - weighted_total)
        per_field_weight = residual_weight / len(remaining_fields)
        for field in remaining_fields:
            weighted_sum += confidence_scores[field] * per_field_weight

    return int(min(100, max(0, round(weighted_sum))))


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

def _build_extraction_prompt(
    raw_content: dict[str, str],
    form_data: dict[str, Any],
) -> str:
    """Construct the user prompt sent to the LLM for structured extraction."""

    sections: list[str] = []

    sections.append(
        "You are a business intelligence analyst.  "
        "Extract structured information about the company described below.\n"
        "For every field, also provide a confidence score (0–100):\n"
        "  • 80–100: extracted from clear, reliable source\n"
        "  • 40–79:  inferred from indirect evidence\n"
        "  • 0–39:   not found or very uncertain (set the field to null)\n"
    )

    if form_data:
        sections.append("=== User-Provided Form Data ===")
        for key, value in form_data.items():
            if value:
                sections.append(f"{key}: {value}")

    for source, content in raw_content.items():
        if content:
            sections.append(f"\n=== {source.replace('_', ' ').title()} ===")
            sections.append(content)

    return "\n".join(sections)


# ---------------------------------------------------------------------------
# Strategy prompt builder
# ---------------------------------------------------------------------------

def _build_strategy_prompt(profile: BusinessProfile) -> str:
    """Construct the user prompt for lead generation strategy creation."""

    lines: list[str] = [
        "Generate a lead generation strategy for the following business.\n",
        "=== BUSINESS PROFILE ===",
    ]

    def _fmt(label: str, value: Any) -> None:
        if value:
            lines.append(f"{label}: {value}")

    _fmt("Company", profile.company_name)
    _fmt("Industry", profile.industry)
    _fmt("Sub-industry", profile.sub_industry)
    _fmt("Customer type", profile.customer_type)  # B2B / B2C / B2B2C
    _fmt("Primary offerings", ", ".join(profile.primary_offerings) if profile.primary_offerings else None)
    _fmt("Value proposition", profile.value_proposition)
    _fmt("Target industries", ", ".join(profile.target_industries) if profile.target_industries else None)
    _fmt("Geographic focus", ", ".join(profile.geographic_focus) if profile.geographic_focus else None)
    _fmt("Ideal lead profile", profile.ideal_lead_profile)
    _fmt("Company size (of target)", profile.company_size)
    if profile.customer_pain_points:
        _fmt("Pain points solved", "; ".join(profile.customer_pain_points[:3]))
    if profile.unique_selling_points:
        _fmt("USPs", "; ".join(profile.unique_selling_points[:3]))

    lines.append(
        "\n=== INSTRUCTIONS ===\n"
        "Generate a lead generation strategy:\n"
        "1. search_queries: 2–4 queries PER source (google_maps, justdial, indiamart, linkedin).\n"
        "   - Each query must be specific: include industry keywords + city/region.\n"
        "   - For B2B businesses: assign higher priority to linkedin and indiamart.\n"
        "   - For B2C/local businesses: assign higher priority to google_maps and justdial.\n"
        "2. required_lead_fields: fields a lead MUST have to be accepted.\n"
        "   - Always include: company_name, phone.\n"
        "   - Add email for B2B; city for local/B2C.\n"
        "3. optional_lead_fields: fields that improve quality but aren't required.\n"
        "4. minimum_score: integer 40–100 (default 60; use 65+ for B2B; 70+ for high-ticket).\n"
        "5. scoring weights: data_completeness + target_match + reachability + recency = 1.0.\n"
        "   - Standard: 0.25 / 0.35 / 0.25 / 0.15\n"
        "   - For B2B with complex sales: raise target_match to 0.40, lower recency to 0.10.\n"
        "6. rationale: 1–2 sentences explaining your choices.\n"
    )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Strategy assembly helpers
# ---------------------------------------------------------------------------

def _assemble_strategy(output: "_LeadGenStrategyOutput") -> "LeadGenStrategy":
    """Convert an LLM-produced _LeadGenStrategyOutput into a LeadGenStrategy.

    Clamps weights so they sum to exactly 1.0 and enforces that all four
    source types are represented in the search queries.
    """
    # Normalise scoring weights so they sum to 1.0
    raw_weights = {
        "data_completeness": output.data_completeness_weight,
        "target_match":      output.target_match_weight,
        "reachability":      output.reachability_weight,
        "recency":           output.recency_weight,
    }
    total = sum(raw_weights.values())
    if total > 0 and abs(total - 1.0) > 0.01:
        raw_weights = {k: v / total for k, v in raw_weights.items()}

    scoring = ScoringCriteria(**raw_weights)

    # Build quality rules; ensure company_name and phone always required
    base_required = set(output.required_lead_fields)
    base_required.update({"company_name", "phone"})

    quality_rules = QualityRules(
        required_fields=sorted(base_required),
        minimum_score=max(40, min(100, output.minimum_score)),
        scoring_weights=dict(raw_weights),
    )

    lead_schema = LeadSchema(
        required_fields=sorted(base_required),
        optional_fields=sorted(set(output.optional_lead_fields) - base_required),
    )

    # Convert search queries and validate sources
    valid_sources = set(LEAD_SOURCES)
    search_queries: list[SearchQuery] = []
    for sq in output.search_queries:
        if sq.source not in valid_sources:
            logger.warning("LLM returned unknown source '%s'; skipping.", sq.source)
            continue
        search_queries.append(
            SearchQuery(
                source=sq.source,
                query=sq.query.strip(),
                location=sq.location,
                priority=max(1, min(5, sq.priority)),
            )
        )

    return LeadGenStrategy(
        search_queries=search_queries,
        lead_schema=lead_schema,
        quality_rules=quality_rules,
        scoring_criteria=scoring,
        minimum_quality_threshold=quality_rules.minimum_score,
        rationale=output.rationale,
    )


def serialize_strategy(strategy: "LeadGenStrategy") -> str:
    """Serialise a LeadGenStrategy to a JSON string.

    The serialised form can be stored in the database (e.g. in the
    ``lead_generation_settings`` table) and later restored via
    :func:`parse_strategy`.  Uses Pydantic's model_dump / model_json_schema
    so all nested models round-trip correctly.  (Req 25.7)

    Parameters
    ----------
    strategy:
        The LeadGenStrategy instance to serialise.

    Returns
    -------
    str
        JSON string representing the strategy.
    """
    return strategy.model_dump_json()


def parse_strategy(json_str: str) -> "LeadGenStrategy":
    """Deserialise a LeadGenStrategy from a JSON string.

    Accepts the JSON produced by :func:`serialize_strategy` and returns a
    fully-validated LeadGenStrategy instance.  (Req 25.7)

    Parameters
    ----------
    json_str:
        JSON string previously produced by ``serialize_strategy()``.

    Returns
    -------
    LeadGenStrategy
        Reconstructed LeadGenStrategy with all fields validated.

    Raises
    ------
    pydantic.ValidationError
        If the JSON does not match the LeadGenStrategy schema.
    json.JSONDecodeError
        If *json_str* is not valid JSON.
    """
    return LeadGenStrategy.model_validate_json(json_str)


def _build_fallback_strategy(profile: "BusinessProfile") -> "LeadGenStrategy":
    """Build a deterministic rule-based strategy when the LLM is unavailable.

    Logic:
    - Determines customer_type (B2B / B2C / B2B2C) from the profile.
    - Uses geographic_focus or defaults to major Indian metros.
    - For B2B: higher priority on LinkedIn + IndiaMART, minimum_score = 65.
    - For B2C/local: higher priority on Google Maps + JustDial, minimum_score = 60.
    """
    customer_type = (profile.customer_type or "").upper()
    is_b2b = "B2B" in customer_type or customer_type == ""
    is_b2c = "B2C" in customer_type

    # Determine industry keyword and locations
    industry_kw = (
        profile.industry
        or (profile.primary_offerings[0] if profile.primary_offerings else "business")
    )
    locations: list[str] = profile.geographic_focus or ["Mumbai", "Delhi", "Bangalore"]
    primary_loc = locations[0]

    # Determine minimum score
    if is_b2b and not is_b2c:
        threshold = _B2B_THRESHOLD
    else:
        threshold = _DEFAULT_THRESHOLD

    # --- Build search queries ---
    queries: list[SearchQuery] = []

    # Google Maps queries (local discovery — higher priority for B2C)
    gm_priority = 2 if is_b2b and not is_b2c else 4
    for loc in locations[:2]:
        queries.append(SearchQuery(
            source="google_maps",
            query=f"{industry_kw} in {loc}",
            location=loc,
            priority=gm_priority,
        ))

    # JustDial queries (Indian SMB directory — higher priority for B2C/local)
    jd_priority = 2 if is_b2b and not is_b2c else 4
    for loc in locations[:2]:
        queries.append(SearchQuery(
            source="justdial",
            query=f"{industry_kw} {loc}",
            location=loc,
            priority=jd_priority,
        ))

    # IndiaMART queries (B2B suppliers / manufacturers — higher priority for B2B)
    im_priority = 4 if is_b2b else 2
    offerings_kw = (
        profile.primary_offerings[0] if profile.primary_offerings else industry_kw
    )
    queries.append(SearchQuery(
        source="indiamart",
        query=offerings_kw,
        location=primary_loc,
        priority=im_priority,
    ))
    if len(locations) > 1:
        queries.append(SearchQuery(
            source="indiamart",
            query=f"{offerings_kw} suppliers",
            location=locations[1],
            priority=im_priority,
        ))

    # LinkedIn queries (professional/B2B — higher priority for B2B)
    li_priority = 5 if is_b2b else 2
    target_title = "decision maker"
    if profile.target_demographics and isinstance(profile.target_demographics, dict):
        target_title = profile.target_demographics.get("job_title", target_title)
    queries.append(SearchQuery(
        source="linkedin",
        query=f"{industry_kw} companies {primary_loc}",
        location=primary_loc,
        priority=li_priority,
    ))
    if profile.target_industries:
        queries.append(SearchQuery(
            source="linkedin",
            query=f"{profile.target_industries[0]} {target_title}",
            location=primary_loc,
            priority=li_priority,
        ))
    else:
        queries.append(SearchQuery(
            source="linkedin",
            query=f"{industry_kw} {target_title} India",
            location=None,
            priority=li_priority,
        ))

    # --- Lead schema ---
    required_fields = ["company_name", "phone"]
    optional_fields = ["website", "linkedin_url", "address", "industry", "company_size"]
    if is_b2b:
        required_fields.append("email")
        optional_fields += ["contact_person_name", "annual_revenue_estimate"]
    else:
        required_fields.append("city")
        optional_fields.append("contact_person_name")

    lead_schema = LeadSchema(
        required_fields=sorted(set(required_fields)),
        optional_fields=sorted(set(optional_fields)),
    )

    # --- Scoring weights ---
    if is_b2b and not is_b2c:
        # B2B: target-match matters more; recency less critical
        scoring = ScoringCriteria(
            data_completeness=0.25,
            target_match=0.40,
            reachability=0.25,
            recency=0.10,
        )
        scoring_weights = {
            "data_completeness": 0.25,
            "target_match":      0.40,
            "reachability":      0.25,
            "recency":           0.10,
        }
    else:
        scoring = ScoringCriteria(**DEFAULT_SCORING_WEIGHTS)
        scoring_weights = dict(DEFAULT_SCORING_WEIGHTS)

    quality_rules = QualityRules(
        required_fields=sorted(set(required_fields)),
        minimum_score=threshold,
        scoring_weights=scoring_weights,
    )

    rationale = (
        f"Fallback rule-based strategy for {'B2B' if is_b2b else 'B2C'} "
        f"{industry_kw} business.  "
        f"{'LinkedIn and IndiaMART' if is_b2b else 'Google Maps and JustDial'} "
        f"prioritised.  Minimum score: {threshold}."
    )

    return LeadGenStrategy(
        search_queries=queries,
        lead_schema=lead_schema,
        quality_rules=quality_rules,
        scoring_criteria=scoring,
        minimum_quality_threshold=threshold,
        rationale=rationale,
    )


# ---------------------------------------------------------------------------
# LLM Service
# ---------------------------------------------------------------------------

class LLMService:
    """Wrapper around the OpenAI API for structured business data extraction.

    Requires the ``instructor`` and ``tiktoken`` packages in addition to
    ``openai``.  If ``instructor`` is not available the service falls back to
    a no-op mode that returns a minimal BusinessProfile with zero scores —
    this preserves startup behaviour in environments where the dependency is
    not yet installed.

    Usage::

        service = LLMService()
        profile = await service.extract_business_data(
            raw_content={"website": "...", "linkedin": "..."},
            form_data={"company_name": "Acme", "industry": "IT"},
        )
    """

    def __init__(self, cost_tracker: Optional[CostTracker] = None) -> None:
        base_url = settings.OPENAI_BASE_URL.strip() or None
        self._model = settings.OPENAI_MODEL.strip() or MODEL
        self._openai_client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=base_url,
        )
        self.cost_tracker = cost_tracker or CostTracker()

        if _INSTRUCTOR_AVAILABLE:
            if base_url:
                self._instructor_client = instructor.from_openai(
                    self._openai_client, mode=instructor.Mode.JSON
                )
            else:
                self._instructor_client = instructor.from_openai(self._openai_client)
        else:
            self._instructor_client = None
            logger.warning(
                "instructor library not installed — LLMService running in stub mode. "
                "Install it with: pip install instructor"
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def extract_business_data(
        self,
        raw_content: dict[str, str],
        form_data: dict[str, Any],
    ) -> BusinessProfile:
        """Extract structured business data from scraped content and form input.

        Parameters
        ----------
        raw_content:
            Mapping of source name → scraped text, e.g.
            ``{"website": "...", "linkedin": "...", "google_search": "..."}``.
            (Req 6.1)
        form_data:
            Dict of fields the user submitted in the onboarding form, e.g.
            ``{"company_name": "Acme", "industry": "IT", "offerings": "..."}``.

        Returns
        -------
        BusinessProfile
            Fully populated profile with per-field confidence scores and an
            overall quality_score.  Fields that could not be extracted are
            set to None (Req 6.10).

        Notes
        -----
        * Trims input to 50 000 tokens before calling the API (Req 6.12).
        * Wraps the API call in a 60-second timeout; returns partial/empty
          results on timeout (Req 6.11).
        """
        # Step 1: enforce token budget (Req 6.12)
        trimmed_content = self._summarize_content(raw_content, MAX_INPUT_TOKENS)

        # Step 2: build the prompt
        prompt = _build_extraction_prompt(trimmed_content, form_data)

        # Step 3: call the LLM with timeout (Req 6.11)
        extracted: _ExtractedBusinessData | None = None
        try:
            extracted = await asyncio.wait_for(
                self._call_llm(prompt),
                timeout=EXTRACTION_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "LLM extraction timed out after %.0f seconds; returning partial results.",
                EXTRACTION_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            logger.error(
                "LLM extraction failed: %s",
                exc,
                exc_info=True,
            )

        # Step 4: assemble BusinessProfile from extracted data
        return self._assemble_profile(extracted, form_data)

    async def generate_follow_up_questions(
        self,
        profile: BusinessProfile,
    ) -> list[FollowUpQuestion]:
        """Generate targeted follow-up questions for low-confidence or missing fields.

        Identifies which fields are missing or have low confidence, then uses
        the LLM to produce a dynamic form with up to 10 questions.  Questions
        for critical fields are marked ``is_mandatory=True`` (Req 7.4).  All
        others are optional (Req 7.5).  (Req 7.3)

        Parameters
        ----------
        profile:
            The BusinessProfile returned by ``extract_business_data``.

        Returns
        -------
        list[FollowUpQuestion]
            Up to 10 questions ordered by priority (mandatory critical fields
            first, optional fields after).  Returns an empty list when no
            follow-up is needed.
        """
        # Identify fields that need follow-up
        low_confidence_fields = self._identify_low_confidence_fields(profile)
        if not low_confidence_fields:
            return []

        prompt = self._build_follow_up_prompt(profile, low_confidence_fields)

        try:
            result = await asyncio.wait_for(
                self._call_follow_up_llm(prompt),
                timeout=EXTRACTION_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            logger.warning("Follow-up question generation timed out; using rule-based fallback.")
            result = None
        except Exception as exc:
            logger.error("Follow-up question generation failed: %s", exc, exc_info=True)
            result = None

        if result is not None:
            questions = result.questions[:10]  # Enforce max 10 (Req 7.3)
        else:
            # Rule-based fallback: generate plain questions for each missing field
            questions = self._fallback_follow_up_questions(low_confidence_fields)

        # Enforce mandatory flag for critical fields (Req 7.4) and optional for others (Req 7.5)
        for q in questions:
            q.is_mandatory = q.field_name in CRITICAL_FIELDS

        # Sort: mandatory first, then optional
        questions.sort(key=lambda q: (not q.is_mandatory, q.field_name))

        return questions[:10]  # Final cap

    # ------------------------------------------------------------------
    # Private follow-up helpers
    # ------------------------------------------------------------------

    def _identify_low_confidence_fields(
        self,
        profile: BusinessProfile,
    ) -> list[dict[str, Any]]:
        """Return fields that need follow-up with their metadata.

        A field needs follow-up when:
        - It is a critical field and its value is None, or
        - It is a critical field and its confidence is below 70 (Req 7.2), or
        - The overall quality_score is below 75 and the field has 0 confidence (Req 7.1).
        """
        low_confidence: list[dict[str, Any]] = []
        confidence_scores = profile.confidence_scores or {}
        quality_score = profile.quality_score or 0

        # Always check critical fields
        field_value_map: dict[str, Any] = {
            "company_name": profile.company_name,
            "industry": profile.industry,
            "primary_offerings": profile.primary_offerings,
            "customer_type": profile.customer_type,
            "ideal_lead_profile": profile.ideal_lead_profile,
        }

        for field_name, value in field_value_map.items():
            confidence = confidence_scores.get(field_name, 0)
            is_missing = value is None
            is_low_confidence = confidence < CRITICAL_FIELD_CONFIDENCE_THRESHOLD

            if is_missing or is_low_confidence:
                low_confidence.append({
                    "field_name": field_name,
                    "is_critical": True,
                    "current_value": value,
                    "confidence": confidence,
                })

        # When quality_score < 75, also check non-critical fields with zero confidence
        if quality_score < FOLLOW_UP_QUALITY_THRESHOLD:
            non_critical_fields = {
                "sub_industry": profile.sub_industry,
                "value_proposition": profile.value_proposition,
                "target_industries": profile.target_industries,
                "customer_pain_points": profile.customer_pain_points,
                "unique_selling_points": profile.unique_selling_points,
                "competitors": profile.competitors,
                "tone_of_voice": profile.tone_of_voice,
                "geographic_focus": profile.geographic_focus,
            }
            for field_name, value in non_critical_fields.items():
                if value is None and confidence_scores.get(field_name, 0) == 0:
                    low_confidence.append({
                        "field_name": field_name,
                        "is_critical": False,
                        "current_value": None,
                        "confidence": 0,
                    })

        return low_confidence

    def _build_follow_up_prompt(
        self,
        profile: BusinessProfile,
        low_confidence_fields: list[dict[str, Any]],
    ) -> str:
        """Build the prompt for follow-up question generation."""
        known_info_parts: list[str] = []
        if profile.company_name:
            known_info_parts.append(f"Company: {profile.company_name}")
        if profile.industry:
            known_info_parts.append(f"Industry: {profile.industry}")
        if profile.primary_offerings:
            known_info_parts.append(f"Offerings: {', '.join(profile.primary_offerings)}")
        if profile.customer_type:
            known_info_parts.append(f"Customer type: {profile.customer_type}")
        if profile.ideal_lead_profile:
            known_info_parts.append(f"Ideal lead: {profile.ideal_lead_profile}")
        if profile.value_proposition:
            known_info_parts.append(f"Value proposition: {profile.value_proposition}")

        known_info = "\n".join(known_info_parts) or "No information available yet."

        field_list_parts: list[str] = []
        for f in low_confidence_fields:
            priority = "CRITICAL" if f["is_critical"] else "optional"
            confidence = f["confidence"]
            field_list_parts.append(
                f"- {f['field_name']} ({priority}, confidence: {confidence}/100)"
            )
        field_list = "\n".join(field_list_parts)

        return (
            "You are a business analyst helping to gather missing information for lead generation.\n\n"
            "KNOWN INFORMATION ABOUT THIS BUSINESS:\n"
            f"{known_info}\n\n"
            "FIELDS THAT NEED CLARIFICATION:\n"
            f"{field_list}\n\n"
            "Generate specific, friendly follow-up questions to fill in these gaps.\n"
            "Rules:\n"
            "- Maximum 10 questions total\n"
            "- For each question, choose field_type: 'text' (short answer), "
            "'textarea' (long answer), or 'select' (multiple choice)\n"
            "- Include options array ONLY for 'select' type questions\n"
            "- For 'customer_type', use select with options: ['B2B', 'B2C', 'B2B2C']\n"
            "- Include a helpful hint for each question\n"
            "- Order critical fields first\n"
            "- Keep questions concise and actionable\n"
        )

    async def _invoke_structured_completion(
        self,
        *,
        messages: list[dict[str, str]],
        response_model: Any,
        temperature: float,
    ) -> Any:
        """Call instructor completion and record OpenAI token usage (Req 24.1, 24.2)."""
        completions = self._instructor_client.chat.completions
        create_with_completion = getattr(completions, "create_with_completion", None)

        completion = None
        if callable(create_with_completion):
            result, completion = await create_with_completion(
                model=self._model,
                messages=messages,
                response_model=response_model,
                temperature=temperature,
                max_retries=2,
            )
        else:
            result = await completions.create(
                model=self._model,
                messages=messages,
                response_model=response_model,
                temperature=temperature,
                max_retries=2,
            )

        usage = getattr(completion, "usage", None)
        prompt_tokens = getattr(usage, "prompt_tokens", None)
        completion_tokens = getattr(usage, "completion_tokens", None)
        if isinstance(prompt_tokens, int) and isinstance(completion_tokens, int):
            self.cost_tracker.record_token_usage(prompt_tokens, completion_tokens)
        else:
            est_in = sum(_count_tokens(m.get("content", "")) for m in messages)
            est_out = _count_tokens(str(result))
            self.cost_tracker.record_token_usage(est_in, est_out)

        return result

    async def _call_follow_up_llm(
        self,
        prompt: str,
    ) -> "_FollowUpQuestionsOutput | None":
        """Call the LLM to generate follow-up questions using instructor."""
        if self._instructor_client is None:
            logger.warning("Skipping follow-up LLM call — instructor not installed.")
            return None

        return await self._invoke_structured_completion(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a business intelligence analyst.  "
                        "Generate clear, targeted follow-up questions to fill in missing "
                        "business profile information needed for lead generation."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            response_model=_FollowUpQuestionsOutput,
            temperature=0.2,
        )

    def _fallback_follow_up_questions(
        self,
        low_confidence_fields: list[dict[str, Any]],
    ) -> list[FollowUpQuestion]:
        """Generate rule-based follow-up questions when the LLM is unavailable."""
        fallback_map: dict[str, dict[str, Any]] = {
            "company_name": {
                "question": "What is the official name of your company?",
                "field_type": "text",
                "hint": "Enter the full registered name of your business.",
            },
            "industry": {
                "question": "Which industry does your company primarily operate in?",
                "field_type": "text",
                "hint": "E.g. 'Information Technology', 'Healthcare', 'Retail'.",
            },
            "primary_offerings": {
                "question": "What are the main products or services your company offers?",
                "field_type": "textarea",
                "hint": "List your key products or services, one per line.",
            },
            "customer_type": {
                "question": "Who are your primary customers?",
                "field_type": "select",
                "options": ["B2B", "B2C", "B2B2C"],
                "hint": "B2B = businesses, B2C = consumers, B2B2C = both.",
            },
            "ideal_lead_profile": {
                "question": "Describe your ideal prospective customer.",
                "field_type": "textarea",
                "hint": "Include details like industry, company size, job title, or location.",
            },
            "sub_industry": {
                "question": "What is the specific sub-industry or niche your company serves?",
                "field_type": "text",
                "hint": "E.g. 'SaaS', 'FinTech', 'EdTech'.",
            },
            "value_proposition": {
                "question": "What is your company's core value proposition?",
                "field_type": "textarea",
                "hint": "Describe the main benefit you deliver to customers in 1–2 sentences.",
            },
            "target_industries": {
                "question": "Which industries do you typically sell into?",
                "field_type": "textarea",
                "hint": "List the industries your customers belong to.",
            },
            "customer_pain_points": {
                "question": "What key problems does your business solve for customers?",
                "field_type": "textarea",
                "hint": "Describe the main challenges your product or service addresses.",
            },
            "unique_selling_points": {
                "question": "What makes your business stand out from competitors?",
                "field_type": "textarea",
                "hint": "List your top differentiators.",
            },
            "competitors": {
                "question": "Who are your main competitors?",
                "field_type": "textarea",
                "hint": "List the names of your direct competitors.",
            },
            "tone_of_voice": {
                "question": "How would you describe your brand's communication style?",
                "field_type": "select",
                "options": ["Professional", "Casual", "Authoritative", "Friendly", "Technical"],
                "hint": "Choose the tone that best reflects your brand.",
            },
            "geographic_focus": {
                "question": "Which cities, states, or countries does your business primarily serve?",
                "field_type": "textarea",
                "hint": "E.g. 'Mumbai, Delhi, Bangalore' or 'India, Southeast Asia'.",
            },
        }

        questions: list[FollowUpQuestion] = []
        for f in low_confidence_fields:
            field_name = f["field_name"]
            if field_name in fallback_map:
                spec = fallback_map[field_name]
                questions.append(
                    FollowUpQuestion(
                        field_name=field_name,
                        question=spec["question"],
                        field_type=spec.get("field_type", "text"),
                        is_mandatory=f["is_critical"],
                        options=spec.get("options"),
                        hint=spec.get("hint"),
                    )
                )
        return questions[:10]

    async def generate_lead_strategy(
        self,
        profile: BusinessProfile,
    ) -> LeadGenStrategy:
        """Create a custom lead generation strategy from a BusinessProfile.

        Analyses ``customer_type``, ``target_industries``, ``geographic_focus``,
        ``ideal_lead_profile``, and ``primary_offerings`` to build tailored search
        queries for Google Maps, JustDial, IndiaMART, and LinkedIn, plus
        quality rules and scoring weights.  (Req 9.1–9.5)

        Parameters
        ----------
        profile:
            The completed BusinessProfile (should have ``enrichment_status``
            == "completed" or "pending_followup").

        Returns
        -------
        LeadGenStrategy
            Fully populated strategy ready for the settings dialog (Req 9.6).
            Falls back to a deterministic rule-based strategy when the LLM is
            unavailable or times out.
        """
        prompt = _build_strategy_prompt(profile)

        llm_output: _LeadGenStrategyOutput | None = None
        try:
            llm_output = await asyncio.wait_for(
                self._call_strategy_llm(prompt),
                timeout=EXTRACTION_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "Lead strategy generation timed out after %.0f s; using fallback.",
                EXTRACTION_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            logger.error(
                "Lead strategy generation failed: %s",
                exc,
                exc_info=True,
            )

        if llm_output is not None:
            return _assemble_strategy(llm_output)

        # Rule-based fallback
        return _build_fallback_strategy(profile)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _call_strategy_llm(
        self,
        prompt: str,
    ) -> "_LeadGenStrategyOutput | None":
        """Call the LLM to generate a lead generation strategy via instructor."""
        if self._instructor_client is None:
            logger.warning("Skipping strategy LLM call — instructor not installed.")
            return None

        return await self._invoke_structured_completion(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a B2B/B2C lead generation expert specialised in the "
                        "Indian market.  Given a business profile, generate a targeted "
                        "lead generation strategy with specific search queries for each "
                        "data source and clear quality rules.  Be specific: include "
                        "industry keywords, city names, and job titles in queries."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            response_model=_LeadGenStrategyOutput,
            temperature=0.3,
        )

    async def _call_llm(
        self,
        prompt: str,
    ) -> _ExtractedBusinessData | None:
        """Call the OpenAI API and return a structured extraction result.

        Uses the ``instructor`` library for validated Pydantic output.
        Falls back to None when ``instructor`` is unavailable.
        """
        if self._instructor_client is None:
            logger.warning("Skipping LLM call — instructor not installed.")
            return None

        return await self._invoke_structured_completion(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a business intelligence analyst specialised in "
                        "extracting structured company data from web content.  "
                        "Return null for any field you cannot determine with reasonable "
                        "confidence, and always provide an honest confidence score."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            response_model=_ExtractedBusinessData,
            temperature=0.1,
        )

    def _summarize_content(
        self,
        raw_content: dict[str, str],
        budget: int,
    ) -> dict[str, str]:
        """Trim source texts so total token count stays within *budget*.

        Public-facing wrapper so callers can invoke it directly if needed.
        Delegates to the module-level ``_summarize_content`` function.
        """
        return _summarize_content(raw_content, budget)

    def _assemble_profile(
        self,
        extracted: _ExtractedBusinessData | None,
        form_data: dict[str, Any],
    ) -> BusinessProfile:
        """Build a BusinessProfile from extracted LLM data and form input.

        When *extracted* is None (timeout or error), falls back to form_data
        values where available, with zero confidence scores.
        """
        if extracted is None:
            # Build a minimal profile from form data alone
            confidence_scores: dict[str, int] = {field: 0 for field in _FIELD_WEIGHTS}
            # Promote form-provided fields to 70 confidence (direct user input)
            for key in ("company_name", "industry", "primary_offerings", "customer_type"):
                form_value = form_data.get(key) or form_data.get("offerings")
                if form_value:
                    confidence_scores[key] = 70

            quality = _compute_quality_score(confidence_scores)

            return BusinessProfile(
                company_name=form_data.get("company_name"),
                industry=form_data.get("industry"),
                primary_offerings=(
                    [form_data["offerings"]] if form_data.get("offerings") else None
                ),
                customer_type=form_data.get("customer_type"),
                ideal_lead_profile=form_data.get("target_customer"),
                website_url=form_data.get("website_url"),
                confidence_scores=confidence_scores,
                quality_score=quality,
            )

        # Map extracted fields to confidence_scores dict
        confidence_scores = {
            "company_name":        extracted.company_name_confidence,
            "industry":            extracted.industry_confidence,
            "sub_industry":        extracted.sub_industry_confidence,
            "company_size":        extracted.company_size_confidence,
            "geographic_focus":    extracted.geographic_focus_confidence,
            "primary_offerings":   extracted.primary_offerings_confidence,
            "value_proposition":   extracted.value_proposition_confidence,
            "pricing_model":       extracted.pricing_model_confidence,
            "customer_type":       extracted.customer_type_confidence,
            "target_industries":   extracted.target_industries_confidence,
            "target_demographics": extracted.target_demographics_confidence,
            "customer_pain_points": extracted.customer_pain_points_confidence,
            "current_lead_sources": extracted.current_lead_sources_confidence,
            "ideal_lead_profile":  extracted.ideal_lead_profile_confidence,
            "monthly_lead_target": extracted.monthly_lead_target_confidence,
            "competitors":         extracted.competitors_confidence,
            "unique_selling_points": extracted.unique_selling_points_confidence,
            "tone_of_voice":       extracted.tone_of_voice_confidence,
        }

        quality = _compute_quality_score(confidence_scores)

        # Merge: prefer extracted value; fall back to form_data for key fields
        def _get(extracted_val: Any, form_key: str) -> Any:
            return extracted_val if extracted_val is not None else form_data.get(form_key)

        return BusinessProfile(
            # Core identity
            company_name=_get(extracted.company_name, "company_name"),
            industry=_get(extracted.industry, "industry"),
            sub_industry=extracted.sub_industry,
            company_size=extracted.company_size,
            geographic_focus=extracted.geographic_focus,
            # URLs
            website_url=_get(extracted.website_url, "website_url"),
            linkedin_url=extracted.linkedin_url,
            social_urls=extracted.social_urls,
            # Offerings
            primary_offerings=(
                extracted.primary_offerings
                or ([form_data["offerings"]] if form_data.get("offerings") else None)
            ),
            value_proposition=extracted.value_proposition,
            pricing_model=extracted.pricing_model,
            # Target customer
            customer_type=extracted.customer_type,
            target_industries=extracted.target_industries,
            target_demographics=extracted.target_demographics,
            customer_pain_points=extracted.customer_pain_points,
            # Lead context
            current_lead_sources=extracted.current_lead_sources,
            ideal_lead_profile=_get(extracted.ideal_lead_profile, "target_customer"),
            monthly_lead_target=extracted.monthly_lead_target,
            # Competitive
            competitors=extracted.competitors,
            unique_selling_points=extracted.unique_selling_points,
            tone_of_voice=extracted.tone_of_voice,
            # Scores
            confidence_scores=confidence_scores,
            quality_score=quality,
        )
