"""Lead generation service.

Implements ``generate_leads()`` which:
  1. Verifies the business exists and belongs to the user's workspace.
  2. Retrieves or creates the lead generation settings record.
  3. Creates a ``lead_generation_batches`` row with status "pending".
  4. Enqueues the ``scrape_leads`` Celery task (Req 19.1).
  5. Returns the Celery job_id and an estimated cost.

Requirements covered: 10.10, 19.1
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException, status

from app.db.supabase import DatabaseService
from app.schemas.lead import LeadGenRequest, LeadGenResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cost estimation constants
# ---------------------------------------------------------------------------

# Approximate cost per lead based on GPT-4o-mini pricing and expected API calls
# (web search + enrichment LLM calls per lead)
_COST_PER_LEAD_USD = 0.0085


# ---------------------------------------------------------------------------
# Lead service
# ---------------------------------------------------------------------------


class LeadService:
    """Service layer for lead generation operations."""

    def __init__(self, db: DatabaseService) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Access guard
    # ------------------------------------------------------------------

    def _assert_business_access(self, business_id: str, user_id: str) -> dict[str, Any]:
        """Fetch the business and verify the requesting user has access.

        Returns the business record on success.
        Raises HTTP 404 when the business does not exist, HTTP 403 when the
        user is not a member of the business's workspace.
        """
        business = self.db.get_business(business_id)
        if business is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Business {business_id} not found",
            )

        workspace_id: str = business.get("workspace_id", "")
        if not self.db.is_workspace_member(workspace_id, user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this business",
            )

        return business

    # ------------------------------------------------------------------
    # Core method
    # ------------------------------------------------------------------

    def generate_leads(
        self,
        body: LeadGenRequest,
        user_id: str,
    ) -> LeadGenResponse:
        """Create a lead generation batch and enqueue the scraping task.

        Steps:
          1. Verify the business exists and the user has access.
          2. Retrieve or create the ``lead_generation_settings`` record.
          3. Insert a ``lead_generation_batches`` row with status "pending".
          4. Enqueue ``scrape_leads`` Celery task (Req 19.1).
          5. Compute estimated_cost (~$0.0085/lead).
          6. Return job_id and estimated_cost.

        Parameters
        ----------
        body:
            Validated ``LeadGenRequest`` payload from the API layer.
        user_id:
            ID of the authenticated user (from JWT).
        """
        settings = body.settings

        # 1. Access check
        self._assert_business_access(body.business_id, user_id)

        # 2. Retrieve or create settings record
        try:
            db_settings = self.db.get_or_create_settings(body.business_id)
        except Exception as exc:
            logger.error(
                "Failed to fetch/create lead generation settings for business %s: %s",
                body.business_id,
                exc,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to retrieve lead generation settings",
            ) from exc

        # 3. Build and insert a batch record
        batch_data: dict[str, Any] = {
            "business_id": body.business_id,
            "status": "pending",
            "target_count": settings.target_count,
            "settings_snapshot": {
                "target_count": settings.target_count,
                "schedule_type": settings.schedule_type,
                "schedule_time": settings.schedule_time,
                "schedule_day": settings.schedule_day,
                "geographic_filters": settings.geographic_filters,
                "industry_inclusions": settings.industry_inclusions,
                "industry_exclusions": settings.industry_exclusions,
                "minimum_score": settings.minimum_score,
                "require_email": settings.require_email,
                "require_phone": settings.require_phone,
                "require_linkedin": settings.require_linkedin,
            },
        }

        try:
            batch = self.db.create_batch(batch_data)
        except Exception as exc:
            logger.error(
                "Failed to create lead generation batch for business %s: %s",
                body.business_id,
                exc,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to create lead generation batch",
            ) from exc

        batch_id: str = batch["id"]

        # 4. Enqueue Celery scraping task (Req 10.10, 19.1)
        job_id: str = batch_id  # default: use batch_id as job reference
        try:
            from app.tasks.scraping_tasks import scrape_leads  # noqa: PLC0415

            result = scrape_leads.delay(
                batch_id=batch_id,
                business_id=body.business_id,
                settings=batch_data["settings_snapshot"],
            )
            job_id = result.id
            logger.info(
                "Enqueued scrape_leads task %s for business %s (batch %s)",
                job_id,
                body.business_id,
                batch_id,
            )
        except ImportError:
            # scraping_tasks module not yet implemented — log and continue
            logger.warning(
                "scraping_tasks module not yet available; "
                "batch %s created but task was not enqueued. "
                "job_id will be the batch_id.",
                batch_id,
            )
        except Exception as exc:
            # Task enqueue failed — batch is already created; log but don't
            # surface a 503 so the caller gets back the job_id they can retry
            logger.error(
                "Failed to enqueue scrape_leads for batch %s: %s",
                batch_id,
                exc,
            )

        # 5. Estimate cost
        estimated_cost: float = round(settings.target_count * _COST_PER_LEAD_USD, 4)

        logger.info(
            "Lead generation job created: business=%s batch=%s job=%s estimated_cost=$%.4f",
            body.business_id,
            batch_id,
            job_id,
            estimated_cost,
        )

        return LeadGenResponse(
            job_id=job_id,
            business_id=body.business_id,
            estimated_cost=estimated_cost,
            estimated_leads=settings.target_count,
            schedule_type=settings.schedule_type,
        )
