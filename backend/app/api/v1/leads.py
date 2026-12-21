"""Lead generation API endpoints: /api/v1/leads

Requirements covered: 10.10, 19.1
"""

import csv
import io
import logging
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response

from app.db.supabase import DatabaseService
from app.dependencies import get_current_user, get_database
from app.schemas.auth import UserResponse
from app.schemas.lead import (
    LeadBulkUpdateRequest,
    LeadGenRequest,
    LeadGenResponse,
    LeadUpdateRequest,
)
from app.services.lead_service import LeadService

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# GET /api/v1/leads
# ---------------------------------------------------------------------------


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    summary="List and filter CRM leads for a business",
)
async def list_leads(
    business_id: str = Query(..., description="Business UUID"),
    pipeline_stage: Optional[str] = Query(None),
    lead_tier: Optional[str] = Query(None),
    generation_batch_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: str = Query("lead_score"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """List paginated, filtered, and sorted CRM leads for a business (Req 20.1-20.10)."""
    svc = LeadService(db)
    svc._assert_business_access(business_id, current_user.id)

    offset = (page - 1) * limit
    filtered = db.get_business_leads(
        business_id=business_id,
        stage=pipeline_stage,
        tier=lead_tier,
        batch_id=generation_batch_id,
        search=search.strip() if search else None,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )

    has_filters = any([pipeline_stage, lead_tier, generation_batch_id, search])
    if has_filters:
        unfiltered = db.get_business_leads(business_id=business_id, limit=1, offset=0)
        total_count = unfiltered.get("total", 0)
    else:
        total_count = filtered.get("total", 0)

    return {
        "leads": filtered.get("leads", []),
        "total_count": total_count,
        "filtered_count": filtered.get("total", 0),
        "page": page,
        "limit": limit,
    }


# ---------------------------------------------------------------------------
# GET /api/v1/leads/batches
# ---------------------------------------------------------------------------


@router.get(
    "/batches",
    status_code=status.HTTP_200_OK,
    summary="List lead generation batches for a business",
)
async def list_lead_batches(
    business_id: str = Query(..., description="Business UUID"),
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Return recent lead generation batches for filter dropdowns and metrics."""
    svc = LeadService(db)
    svc._assert_business_access(business_id, current_user.id)
    batches = db.get_business_batches(business_id=business_id)
    return {"batches": batches}


# ---------------------------------------------------------------------------
# POST /api/v1/leads/generate
# ---------------------------------------------------------------------------


@router.post(
    "/generate",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=LeadGenResponse,
    summary="Start a lead generation job",
)
async def generate_leads(
    body: LeadGenRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Enqueue a lead generation job for the given business (Req 10.10, 19.1).

    - Verifies the authenticated user has access to the business.
    - Creates a ``lead_generation_batches`` row with status "pending".
    - Enqueues a Celery ``scrape_leads`` task on the "scraping" queue (Req 19.1).
    - Returns the job_id and an estimated cost.

    Returns HTTP 202 Accepted because the work is performed asynchronously.
    Use ``GET /api/v1/jobs/:job_id/status`` to track progress.
    """
    svc = LeadService(db)
    try:
        return svc.generate_leads(body, current_user.id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Unexpected error while creating lead generation job for business %s: %s",
            body.business_id,
            exc,
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Lead generation service is temporarily unavailable. Please try again.",
        ) from exc


# ---------------------------------------------------------------------------
# PATCH /api/v1/leads/bulk
# ---------------------------------------------------------------------------

MAX_BULK_LEADS = 100
CSV_EXPORT_COLUMNS = [
    "id",
    "company_name",
    "contact_person_name",
    "email",
    "phone",
    "industry",
    "company_size",
    "annual_revenue_estimate",
    "website",
    "linkedin_url",
    "city",
    "state",
    "country",
    "lead_score",
    "lead_tier",
    "pipeline_stage",
    "assigned_to",
    "source",
    "source_url",
    "notes",
    "created_at",
]


@router.patch(
    "/bulk",
    status_code=status.HTTP_200_OK,
    summary="Perform bulk action on up to 100 leads",
)
async def bulk_update_leads(
    body: LeadBulkUpdateRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Apply change_stage, assign_user, or add_tag to up to 100 leads (Req 22.3, 22.4, 22.6)."""
    svc = LeadService(db)
    svc._assert_business_access(body.business_id, current_user.id)

    leads = db.get_leads_by_ids(body.lead_ids, business_id=body.business_id)
    if not leads:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching leads found for this business",
        )

    valid_ids = [lead["id"] for lead in leads]

    if body.action == "change_stage":
        updated = db.bulk_update_leads(valid_ids, {"pipeline_stage": body.pipeline_stage})
        return {"updated_count": len(updated), "leads": updated}

    if body.action == "assign_user":
        updated = db.bulk_update_leads(
            valid_ids, {"assigned_to": body.assigned_to.strip()}
        )
        return {"updated_count": len(updated), "leads": updated}

    # action == "add_tag"
    tag = body.tag.strip()
    tag_marker = f"[tag:{tag}]"
    updated_leads = []
    for lead in leads:
        if "tags" in lead and isinstance(lead.get("tags"), list):
            existing_tags = lead["tags"]
            if tag not in existing_tags:
                res = db.update_lead(lead["id"], {"tags": [*existing_tags, tag]})
                if res:
                    updated_leads.append(res)
            else:
                updated_leads.append(lead)
        else:
            existing_notes = (lead.get("notes") or "").strip()
            if tag_marker not in existing_notes:
                new_notes = f"{existing_notes}\n{tag_marker}".strip()
                res = db.update_lead(lead["id"], {"notes": new_notes})
                if res:
                    updated_leads.append(res)
            else:
                updated_leads.append(lead)

    return {"updated_count": len(updated_leads), "leads": updated_leads}


# ---------------------------------------------------------------------------
# GET /api/v1/leads/export
# ---------------------------------------------------------------------------


@router.get(
    "/export",
    status_code=status.HTTP_200_OK,
    summary="Export up to 100 leads as CSV",
)
async def export_leads_csv(
    business_id: str = Query(..., description="Business UUID"),
    lead_ids: Optional[str] = Query(
        None,
        description="Comma-separated lead UUIDs (max 100). Omit to export top 100.",
    ),
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Generate a CSV download for selected or business leads (Req 22.5, 22.6)."""
    svc = LeadService(db)
    svc._assert_business_access(business_id, current_user.id)

    if lead_ids:
        parsed_ids = [item.strip() for item in lead_ids.split(",") if item.strip()]
        if len(parsed_ids) > MAX_BULK_LEADS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Bulk export is limited to {MAX_BULK_LEADS} leads per action",
            )
        rows = db.get_leads_by_ids(parsed_ids, business_id=business_id)
    else:
        res = db.get_business_leads(
            business_id=business_id,
            limit=MAX_BULK_LEADS,
            offset=0,
        )
        rows = res.get("leads", [])

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_EXPORT_COLUMNS)
    for lead in rows:
        writer.writerow([lead.get(col, "") if lead.get(col) is not None else "" for col in CSV_EXPORT_COLUMNS])

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="leads-export.csv"'},
    )


# ---------------------------------------------------------------------------
# GET /api/v1/leads/{lead_id}
# ---------------------------------------------------------------------------


@router.get(
    "/{lead_id}",
    status_code=status.HTTP_200_OK,
    summary="Get full details for a single lead",
)
async def get_lead_detail(
    lead_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Return all fields for a single lead after verifying workspace access (Req 21.1-21.5)."""
    lead = db.get_lead(lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    svc = LeadService(db)
    svc._assert_business_access(lead["business_id"], current_user.id)
    return {"lead": lead}


# ---------------------------------------------------------------------------
# PATCH /api/v1/leads/{lead_id}
# ---------------------------------------------------------------------------


@router.patch(
    "/{lead_id}",
    status_code=status.HTTP_200_OK,
    summary="Update lead fields, notes, or pipeline stage",
)
async def update_lead_detail(
    lead_id: str,
    body: LeadUpdateRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Validate and persist inline edits, notes, or pipeline stage changes (Req 21.4, 21.6-21.9)."""
    lead = db.get_lead(lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    svc = LeadService(db)
    svc._assert_business_access(lead["business_id"], current_user.id)

    updates = body.model_dump(exclude_unset=True)
    if not updates:
        return {"lead": lead}

    updated = db.update_lead(lead_id, updates)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )
    return {"lead": updated}
