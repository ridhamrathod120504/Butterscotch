"""Business API endpoints: /api/v1/businesses"""

import logging
import mimetypes
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.db.supabase import DatabaseService, get_supabase_client
from app.dependencies import get_current_user, get_database
from app.schemas.auth import UserResponse
from app.schemas.business import (
    BusinessCreate,
    BusinessResponse,
    BusinessUpdate,
    FollowUpAnswersRequest,
    FollowUpQuestion,
    FollowUpQuestionsResponse,
)
from app.services.business_service import BusinessService
from app.services.llm_service import (
    CRITICAL_FIELDS,
    FOLLOW_UP_QUALITY_THRESHOLD,
    CRITICAL_FIELD_CONFIDENCE_THRESHOLD,
    BusinessProfile,
    LLMService,
    FollowUpQuestion as LLMFollowUpQuestion,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Constants (Req 3.6)
# ---------------------------------------------------------------------------

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024   # 10 MB
MAX_FILES_PER_BUSINESS = 5
DOCUMENT_BUCKET = "business-documents"

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx"}


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _has_missing_critical_fields(
    business: dict[str, Any],
    confidence_scores: dict[str, Any],
) -> bool:
    """Return True when any critical field is null or has confidence < 70 (Req 7.2)."""
    critical_field_map = {
        "company_name": business.get("company_name"),
        "industry": business.get("industry"),
        "primary_offerings": business.get("primary_offerings"),
        "customer_type": business.get("customer_type"),
        "ideal_lead_profile": business.get("ideal_lead_profile"),
    }
    for field_name, value in critical_field_map.items():
        if value is None:
            return True
        confidence = confidence_scores.get(field_name, 0)
        if confidence < CRITICAL_FIELD_CONFIDENCE_THRESHOLD:
            return True
    return False


def _business_dict_to_profile(
    business: dict[str, Any],
    confidence_scores: dict[str, Any],
    quality_score: int,
) -> BusinessProfile:
    """Convert a raw business dict from Supabase to a BusinessProfile for the LLM service."""
    primary_offerings = business.get("primary_offerings")
    if isinstance(primary_offerings, str) and primary_offerings:
        primary_offerings = [primary_offerings]
    elif not isinstance(primary_offerings, list):
        primary_offerings = None

    return BusinessProfile(
        company_name=business.get("company_name"),
        industry=business.get("industry"),
        sub_industry=business.get("sub_industry"),
        company_size=business.get("company_size"),
        geographic_focus=business.get("geographic_focus"),
        website_url=business.get("website_url"),
        linkedin_url=business.get("linkedin_url"),
        social_urls=business.get("social_urls"),
        primary_offerings=primary_offerings,
        value_proposition=business.get("value_proposition"),
        customer_type=business.get("customer_type"),
        target_industries=business.get("target_industries"),
        target_demographics=business.get("target_demographics"),
        customer_pain_points=business.get("customer_pain_points"),
        current_lead_sources=business.get("current_lead_sources"),
        ideal_lead_profile=business.get("ideal_lead_profile"),
        monthly_lead_target=business.get("monthly_lead_target"),
        competitors=business.get("competitors"),
        unique_selling_points=business.get("unique_selling_points"),
        tone_of_voice=business.get("tone_of_voice"),
        confidence_scores={k: int(v) for k, v in (confidence_scores or {}).items()},
        quality_score=quality_score,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/businesses?workspace_id=...
# ---------------------------------------------------------------------------


@router.get(
    "/",
    summary="List businesses in a workspace",
    response_model=dict,
)
async def list_businesses(
    workspace_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Return all businesses belonging to *workspace_id* (Req 3.1).

    If *workspace_id* is omitted, resolves the user's first workspace.
    Only accessible to authenticated workspace members (Req 2.3, 2.7).
    """
    target_ws = workspace_id
    if not target_ws:
        user_workspaces = db.get_user_workspaces(current_user.id)
        if not user_workspaces:
            return {"businesses": [], "total": 0}
        target_ws = user_workspaces[0].get("workspace_id")
        if not target_ws:
            return {"businesses": [], "total": 0}

    svc = BusinessService(db)
    businesses = svc.list_businesses(target_ws, current_user.id, limit=limit, offset=offset)
    return {"businesses": businesses, "total": len(businesses)}


# ---------------------------------------------------------------------------
# POST /api/v1/businesses
# ---------------------------------------------------------------------------


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Create a business profile and start enrichment",
)
async def create_business(
    body: BusinessCreate,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Create a new business profile and trigger enrichment (Req 3.8).

    Returns the created business record and an optional enrichment job_id.
    The job_id is None when the enrichment task module is not yet available
    (a warning is logged in that case; it will be fully wired in task 2.11).
    """
    svc = BusinessService(db)

    try:
        business = svc.create_business(body, current_user.id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to create business: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to create business profile",
        ) from exc

    # Enqueue enrichment task defensively — the task module may not exist yet.
    job_id: str | None = None
    try:
        from app.tasks.enrichment_tasks import enrich_business  # noqa: PLC0415

        result = enrich_business.delay(business["id"])
        job_id = result.id
        logger.info("Enqueued enrichment task %s for business %s", job_id, business["id"])
    except ImportError:
        logger.warning(
            "Enrichment task module not available yet (task 2.11); "
            "business %s will not be enriched automatically.",
            business["id"],
        )
    except Exception as exc:
        logger.warning(
            "Failed to enqueue enrichment task for business %s: %s",
            business["id"],
            exc,
        )

    return {"business": business, "job_id": job_id}


# ---------------------------------------------------------------------------
# GET /api/v1/businesses/:id
# ---------------------------------------------------------------------------


@router.get(
    "/{business_id}",
    summary="Get a business profile",
)
async def get_business(
    business_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Return a single business by ID (Req 3.1).

    Raises HTTP 403 if the user is not in the business's workspace.
    Raises HTTP 404 if the business does not exist.
    """
    svc = BusinessService(db)
    return svc.get_business(business_id, current_user.id)


# ---------------------------------------------------------------------------
# PATCH /api/v1/businesses/:id
# ---------------------------------------------------------------------------


@router.patch(
    "/{business_id}",
    summary="Update a business profile",
)
async def update_business(
    business_id: str,
    body: BusinessUpdate,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Apply a partial update to a business profile (Req 3.8).

    Only non-null fields are written.  Raises HTTP 400 when the body is empty,
    HTTP 403 on permission failure, and HTTP 404 when the business is missing.
    """
    svc = BusinessService(db)
    try:
        return svc.update_business(business_id, body, current_user.id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to update business %s: %s", business_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to update business profile",
        ) from exc


# ---------------------------------------------------------------------------
# DELETE /api/v1/businesses/:id
# ---------------------------------------------------------------------------


@router.delete(
    "/{business_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a business profile",
)
async def delete_business(
    business_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Delete a business and all its associated data (cascaded by DB).

    Raises HTTP 403 on permission failure, HTTP 404 when the business is missing.
    """
    svc = BusinessService(db)
    try:
        svc.delete_business(business_id, current_user.id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to delete business %s: %s", business_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to delete business profile",
        ) from exc

    return {"success": True}


# ---------------------------------------------------------------------------
# GET /api/v1/businesses/:id/follow-up
# ---------------------------------------------------------------------------


@router.get(
    "/{business_id}/follow-up",
    summary="Get follow-up questions for a business",
    response_model=FollowUpQuestionsResponse,
)
async def get_follow_up_questions(
    business_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Return dynamically generated follow-up questions when needed (Req 7.1–7.5).

    Returns ``needs_follow_up=False`` with an empty questions list when:
    - quality_score >= 75 AND all critical fields are present/confident, OR
    - follow-up has already been completed for this business (Req 7.7).

    When follow-up IS needed, returns up to 10 questions with mandatory/optional
    flags set based on whether each field is critical (Req 7.3, 7.4, 7.5).
    """
    svc = BusinessService(db)
    business = svc.get_business(business_id, current_user.id)

    # Req 7.7: enforce maximum 1 follow-up round per business profile
    if business.get("follow_up_completed", False):
        return FollowUpQuestionsResponse(
            business_id=business_id,
            needs_follow_up=False,
            reason="none",
            questions=[],
        )

    quality_score: int = business.get("quality_score") or 0
    confidence_scores: dict[str, Any] = business.get("confidence_scores") or {}

    # Determine whether follow-up is needed and why
    low_quality = quality_score < FOLLOW_UP_QUALITY_THRESHOLD  # Req 7.1
    missing_critical = _has_missing_critical_fields(business, confidence_scores)  # Req 7.2

    if not low_quality and not missing_critical:
        return FollowUpQuestionsResponse(
            business_id=business_id,
            needs_follow_up=False,
            reason="none",
            questions=[],
        )

    # Build a BusinessProfile from the stored business record for the LLM service
    profile = _business_dict_to_profile(business, confidence_scores, quality_score)

    llm_svc = LLMService()
    llm_questions: list[LLMFollowUpQuestion] = await llm_svc.generate_follow_up_questions(profile)

    # Convert LLM FollowUpQuestion → schema FollowUpQuestion
    schema_questions: list[FollowUpQuestion] = [
        FollowUpQuestion(
            field_name=q.field_name,
            question=q.question,
            field_type=q.field_type,
            is_mandatory=q.is_mandatory,
            options=q.options,
            hint=q.hint,
        )
        for q in llm_questions
    ]

    if low_quality and missing_critical:
        reason = "both"
    elif low_quality:
        reason = "low_quality_score"
    else:
        reason = "missing_critical_fields"

    return FollowUpQuestionsResponse(
        business_id=business_id,
        needs_follow_up=True,
        reason=reason,
        questions=schema_questions,
    )


# ---------------------------------------------------------------------------
# POST /api/v1/businesses/:id/follow-up
# ---------------------------------------------------------------------------


@router.post(
    "/{business_id}/follow-up",
    summary="Submit follow-up answers and re-extract business data",
)
async def submit_follow_up(
    business_id: str,
    body: FollowUpAnswersRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Accept follow-up answers and trigger re-extraction (Req 7.6, 7.7, 7.8).

    - Rejects the request with HTTP 400 when follow-up has already been
      completed (Req 7.7, 1-round limit).
    - Merges the submitted answers into the existing scraped content and
      re-extracts the full BusinessProfile (Req 7.8).
    - Marks ``follow_up_completed=True`` on the business record so the
      1-round limit is enforced on future calls (Req 7.7).
    - Returns the updated business record with the new quality_score.
    """
    svc = BusinessService(db)
    business = svc.get_business(business_id, current_user.id)

    # Req 7.7: enforce maximum 1 follow-up round
    if business.get("follow_up_completed", False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Follow-up has already been completed for this business. Only one round is allowed.",
        )

    answers: dict[str, str] = body.answers

    # Build form_data from the existing business record merged with follow-up answers
    form_data: dict[str, Any] = {
        "company_name": business.get("company_name"),
        "industry": business.get("industry"),
        "offerings": (
            ", ".join(business["primary_offerings"])
            if isinstance(business.get("primary_offerings"), list)
            else str(business.get("primary_offerings") or "")
        ),
        "target_customer": business.get("ideal_lead_profile"),
        "website_url": business.get("website_url"),
        "customer_type": business.get("customer_type"),
    }

    # Build supplementary raw_content from follow-up answers (Req 7.8)
    answer_lines: list[str] = [
        "=== User Follow-up Answers ===",
        "The business owner provided the following additional information:",
    ]
    for field_name, answer in answers.items():
        answer_lines.append(f"{field_name}: {answer}")

    # Merge answers into form_data for direct field updates
    field_map = {
        "company_name": "company_name",
        "industry": "industry",
        "primary_offerings": "offerings",
        "customer_type": "customer_type",
        "ideal_lead_profile": "target_customer",
    }
    for field_name, answer in answers.items():
        if field_name in field_map:
            form_data[field_map[field_name]] = answer
        else:
            # Non-mapped fields go into additional context
            form_data.setdefault("additional_context", "")
            form_data["additional_context"] += f"\n{field_name}: {answer}"

    raw_content: dict[str, str] = {
        "follow_up_answers": "\n".join(answer_lines),
    }

    # Include existing scraped content if present
    if business.get("additional_context"):
        raw_content["additional_context"] = business["additional_context"]

    # Re-extract business data incorporating the new information (Req 7.8)
    llm_svc = LLMService()
    try:
        profile = await llm_svc.extract_business_data(raw_content, form_data)
    except Exception as exc:
        logger.error("Re-extraction failed for business %s: %s", business_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Re-extraction service is temporarily unavailable. Please try again.",
        ) from exc

    # Persist the re-extracted fields and mark follow_up_completed=True (Req 7.7)
    updates: dict[str, Any] = {
        "follow_up_completed": True,
        "quality_score": profile.quality_score,
        "confidence_scores": profile.confidence_scores,
        "enrichment_status": "completed",
    }

    # Update extractable fields that were improved
    if profile.company_name:
        updates["company_name"] = profile.company_name
    if profile.industry:
        updates["industry"] = profile.industry
    if profile.sub_industry:
        updates["sub_industry"] = profile.sub_industry
    if profile.primary_offerings:
        updates["primary_offerings"] = profile.primary_offerings
    if profile.customer_type:
        updates["customer_type"] = profile.customer_type
    if profile.ideal_lead_profile:
        updates["ideal_lead_profile"] = profile.ideal_lead_profile
    if profile.value_proposition:
        updates["value_proposition"] = profile.value_proposition
    if profile.target_industries:
        updates["target_industries"] = profile.target_industries
    if profile.target_demographics:
        updates["target_demographics"] = profile.target_demographics
    if profile.customer_pain_points:
        updates["customer_pain_points"] = profile.customer_pain_points
    if profile.unique_selling_points:
        updates["unique_selling_points"] = profile.unique_selling_points
    if profile.competitors:
        updates["competitors"] = profile.competitors
    if profile.tone_of_voice:
        updates["tone_of_voice"] = profile.tone_of_voice
    if profile.geographic_focus:
        updates["geographic_focus"] = profile.geographic_focus
    if profile.linkedin_url:
        updates["linkedin_url"] = profile.linkedin_url
    if profile.social_urls:
        updates["social_urls"] = profile.social_urls
    if profile.pricing_model:
        updates["pricing_model"] = profile.pricing_model.model_dump()
    if profile.current_lead_sources:
        updates["current_lead_sources"] = profile.current_lead_sources
    if profile.monthly_lead_target:
        updates["monthly_lead_target"] = profile.monthly_lead_target

    updated_business = db.update_business(business_id, updates)
    if updated_business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business {business_id} not found",
        )

    logger.info(
        "Follow-up re-extraction complete for business %s; new quality_score=%s",
        business_id,
        profile.quality_score,
    )

    return {
        "business": updated_business,
        "quality_score": profile.quality_score,
        "follow_up_completed": True,
    }


# ---------------------------------------------------------------------------
# POST /api/v1/businesses/:id/documents
# ---------------------------------------------------------------------------


@router.post(
    "/{business_id}/documents",
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document for a business",
)
async def upload_document(
    business_id: str,
    file: UploadFile = File(...),
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Upload a single document file (PDF / DOC / DOCX) to Supabase Storage.

    - Validates file type and size (Req 3.6)
    - Stores file in ``business-documents`` bucket
    - Returns the public URL for the uploaded file
    """
    # --- Validate file type -------------------------------------------------

    content_type = file.content_type or ""
    extension = ""
    if file.filename:
        _, extension = mimetypes.splitext(file.filename.lower())

    is_allowed_mime = content_type in ALLOWED_MIME_TYPES
    is_allowed_ext = extension in ALLOWED_EXTENSIONS

    if not (is_allowed_mime or is_allowed_ext):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "File type not allowed. Only PDF, DOC, and DOCX files are accepted. "
                f"Received content type: '{content_type}', extension: '{extension}'."
            ),
        )

    # --- Read & size-check --------------------------------------------------

    contents = await file.read()
    file_size = len(contents)

    if file_size > MAX_FILE_SIZE_BYTES:
        size_mb = file_size / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"File size {size_mb:.1f} MB exceeds the 10 MB limit. "
                "Please reduce the file size and try again."
            ),
        )

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Uploaded file is empty.",
        )

    # --- Access + document count check --------------------------------------

    svc = BusinessService(db)
    business = svc.get_business(business_id, current_user.id)

    existing_urls: list[str] = business.get("document_urls") or []
    if len(existing_urls) >= MAX_FILES_PER_BUSINESS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"This business already has {MAX_FILES_PER_BUSINESS} documents attached. "
                "Remove a document before uploading a new one."
            ),
        )

    # --- Upload to Supabase Storage -----------------------------------------

    safe_filename = (file.filename or "document")[-60:]
    storage_path = f"{business_id}/{uuid.uuid4().hex}_{safe_filename}"

    try:
        supabase = get_supabase_client()
        supabase.storage.from_(DOCUMENT_BUCKET).upload(
            path=storage_path,
            file=contents,
            file_options={"content-type": content_type or "application/octet-stream"},
        )
        public_url: str = supabase.storage.from_(DOCUMENT_BUCKET).get_public_url(storage_path)
    except Exception as exc:
        logger.error("Supabase Storage upload failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Document storage service is temporarily unavailable. Please try again.",
        ) from exc

    # --- Persist URL in business record -------------------------------------

    updated_urls = existing_urls + [public_url]
    try:
        db.update_business(business_id, {"document_urls": updated_urls})
    except Exception as exc:
        logger.warning(
            "Uploaded file to storage but failed to update business record: %s", exc
        )

    logger.info(
        "Document uploaded for business %s: %s (%d bytes)",
        business_id,
        storage_path,
        file_size,
    )
    return {"url": public_url, "filename": file.filename, "size_bytes": file_size}


# ---------------------------------------------------------------------------
# DELETE /api/v1/businesses/:id/documents
# ---------------------------------------------------------------------------


@router.delete(
    "/{business_id}/documents",
    summary="Remove a document from a business",
)
async def delete_document(
    business_id: str,
    file_url: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Remove a document URL from the business record (and from storage).

    *file_url* must match one of the URLs stored in ``document_urls``.
    """
    svc = BusinessService(db)
    business = svc.get_business(business_id, current_user.id)

    existing_urls: list[str] = business.get("document_urls") or []
    if file_url not in existing_urls:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document URL not found on this business",
        )

    updated_urls = [u for u in existing_urls if u != file_url]
    db.update_business(business_id, {"document_urls": updated_urls})

    # Best-effort removal from Supabase Storage
    try:
        marker = f"/object/public/{DOCUMENT_BUCKET}/"
        if marker in file_url:
            storage_path = file_url.split(marker, 1)[1]
            supabase = get_supabase_client()
            supabase.storage.from_(DOCUMENT_BUCKET).remove([storage_path])
            logger.info("Deleted storage object: %s", storage_path)
    except Exception as exc:
        logger.warning("Could not remove file from storage: %s", exc)

    return {"success": True, "document_urls": updated_urls}
