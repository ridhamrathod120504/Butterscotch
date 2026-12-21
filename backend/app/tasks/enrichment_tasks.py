"""Celery task for business enrichment.

Implements the ``enrich_business`` task that orchestrates all enrichment
steps for a submitted business profile:

  1. Mark business as "enriching" (Req 19.6)
  2. Scrape all web sources in parallel (Req 4.1)
  3. Aggregate content and extract structured data via LLM (Req 6.1)
  4. Store the enriched fields back to Supabase (Req 19.8)
  5. Decide final status: "completed" or "pending_followup" (Req 7.1, 7.2)
  6. Emit progress metadata every ~10 seconds (Req 19.7)
  7. On error: set status to "failed" and re-raise for Celery retry (Req 19.9)

Retry policy: up to 2 retries with exponential back-off (Req 19.10).
Time limits: 3 600 s hard / 3 000 s soft (Req 19.4, 19.5).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from celery.exceptions import SoftTimeLimitExceeded

from app.celery_app import celery_app
from app.db.redis import get_redis_client
from app.db.supabase import DatabaseService
from app.services.enrichment_service import EnrichmentService
from app.services.llm_service import LLMService, BusinessProfile
from app.services.websocket_service import (
    broadcast_completion,
    broadcast_failure,
    broadcast_progress,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Quality threshold below which follow-up is required (Req 7.1)
_FOLLOWUP_QUALITY_THRESHOLD = 75

# Critical fields that trigger follow-up when null or low-confidence (Req 7.2)
_CRITICAL_FIELDS: frozenset[str] = frozenset(
    {
        "company_name",
        "industry",
        "primary_offerings",
        "customer_type",
        "ideal_lead_profile",
    }
)

# Minimum confidence for a critical field to be considered acceptable (Req 7.2)
_CRITICAL_FIELD_MIN_CONFIDENCE = 70

# Redis key TTL for progress metadata (seconds)
_PROGRESS_TTL = 7200  # 2 hours


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _broadcast(coro) -> None:
    """Run an async broadcast coroutine from synchronous Celery task code.

    Uses a fresh event loop so it doesn't conflict with any loop already
    running in the worker process.  Errors are swallowed so a failed
    broadcast never aborts the enrichment task itself.
    """
    try:
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(coro)
        finally:
            loop.close()
    except Exception as exc:  # noqa: BLE001
        logger.warning("WebSocket broadcast failed (non-fatal): %s", exc)


def _update_redis_progress(
    job_id: str,
    progress: int,
    message: str,
    status: str = "in_progress",
) -> None:
    """Write progress metadata to Redis so the API can poll it (Req 19.7).

    Keys follow the pattern used by other services in the codebase:
    ``job:<job_id>`` → hash with ``progress``, ``message``, ``status``,
    ``updated_at``.
    """
    try:
        redis = get_redis_client()
        redis.hset(
            f"job:{job_id}",
            mapping={
                "progress": progress,
                "message": message,
                "status": status,
                "updated_at": datetime.now(tz=timezone.utc).isoformat(),
            },
        )
        redis.expire(f"job:{job_id}", _PROGRESS_TTL)
    except Exception as exc:  # noqa: BLE001
        # Progress updates are best-effort; a Redis failure must not abort the task
        logger.warning(
            "Failed to update Redis progress for job '%s': %s",
            job_id,
            exc,
            extra={"job_id": job_id, "progress": progress, "error": str(exc)},
        )


def _needs_follow_up(profile: BusinessProfile) -> bool:
    """Return True when the enriched profile requires a follow-up questionnaire.

    Triggers follow-up when:
    - quality_score is below 75 (Req 7.1), OR
    - any critical field is null or has confidence < 70 (Req 7.2)
    """
    # Check overall quality score
    if profile.quality_score is not None and profile.quality_score < _FOLLOWUP_QUALITY_THRESHOLD:
        logger.debug(
            "Follow-up needed: quality_score=%s < threshold=%s",
            profile.quality_score,
            _FOLLOWUP_QUALITY_THRESHOLD,
        )
        return True

    # Check each critical field
    for field in _CRITICAL_FIELDS:
        value = getattr(profile, field, None)
        confidence = profile.confidence_scores.get(field, 0)

        if value is None:
            logger.debug(
                "Follow-up needed: critical field '%s' is null",
                field,
            )
            return True

        if confidence < _CRITICAL_FIELD_MIN_CONFIDENCE:
            logger.debug(
                "Follow-up needed: critical field '%s' confidence=%s < %s",
                field,
                confidence,
                _CRITICAL_FIELD_MIN_CONFIDENCE,
            )
            return True

    return False


def _build_business_update(profile: BusinessProfile) -> dict[str, Any]:
    """Convert a BusinessProfile into a Supabase update dict.

    Only includes fields that are present in the ``businesses`` table schema.
    JSON-serialisable lists / dicts are stored as JSONB columns via the
    Supabase client which handles Python dicts/lists natively.
    """
    update: dict[str, Any] = {
        "enriched_at": datetime.now(tz=timezone.utc).isoformat(),
        "quality_score": profile.quality_score,
        "confidence_scores": profile.confidence_scores,
        # Core identity
        "industry": profile.industry,
        "sub_industry": profile.sub_industry,
        "company_size": profile.company_size,
        "geographic_focus": profile.geographic_focus,
        # URLs — only overwrite when the LLM found a value
        "linkedin_url": profile.linkedin_url,
        "social_urls": profile.social_urls,
        # Offerings
        "primary_offerings": profile.primary_offerings,
        "value_proposition": profile.value_proposition,
        "pricing_model": (
            profile.pricing_model.model_dump() if profile.pricing_model else None
        ),
        # Target customer
        "customer_type": profile.customer_type,
        "target_industries": profile.target_industries,
        "target_demographics": profile.target_demographics,
        "customer_pain_points": profile.customer_pain_points,
        # Lead context
        "current_lead_sources": profile.current_lead_sources,
        "ideal_lead_profile": profile.ideal_lead_profile,
        "monthly_lead_target": profile.monthly_lead_target,
        # Competitive
        "competitors": profile.competitors,
        "unique_selling_points": profile.unique_selling_points,
        "tone_of_voice": profile.tone_of_voice,
    }

    # Only overwrite company_name if the LLM returned one (form value is
    # authoritative; LLM value is a cross-check)
    if profile.company_name:
        update["company_name"] = profile.company_name

    # Only overwrite website_url if the LLM found one
    if profile.website_url:
        update["website_url"] = profile.website_url

    # Remove None values so we don't accidentally null out existing DB columns
    return {k: v for k, v in update.items() if v is not None}


# ---------------------------------------------------------------------------
# Celery task
# ---------------------------------------------------------------------------


@celery_app.task(
    bind=True,
    name="app.tasks.enrichment_tasks.enrich_business",
    queue="enrichment",
    max_retries=2,
    time_limit=3600,
    soft_time_limit=3000,
    # Retry automatically on transient network / timeout errors
    autoretry_for=(
        ConnectionError,
        TimeoutError,
        OSError,
    ),
    retry_backoff=True,          # Exponential back-off between auto-retries
    retry_backoff_max=120,       # Cap individual delay at 2 minutes
    retry_jitter=True,           # Add randomness to avoid thundering herd
    acks_late=True,
    reject_on_worker_lost=True,
)
def enrich_business(self, business_id: str) -> dict[str, Any]:
    """Enrich a business profile by scraping web sources and running LLM extraction.

    Parameters
    ----------
    business_id:
        UUID of the business row in Supabase.

    Returns
    -------
    dict
        Summary dict with ``status``, ``quality_score``, ``business_id``.

    Raises
    ------
    Exception
        Re-raised after logging so Celery can apply its retry / failure policy.
    """
    # job_id doubles as the Celery task request ID so the API can correlate
    job_id: str = self.request.id or business_id

    logger.info(
        "Starting enrichment task for business '%s' (job_id=%s, attempt=%s)",
        business_id,
        job_id,
        self.request.retries + 1,
        extra={
            "task": "enrich_business",
            "business_id": business_id,
            "job_id": job_id,
            "attempt": self.request.retries + 1,
        },
    )

    db = DatabaseService()

    # ------------------------------------------------------------------
    # Step 1: Mark business as "enriching" (Req 19.6)
    # ------------------------------------------------------------------
    try:
        db.update_business(
            business_id,
            {
                "enrichment_status": "enriching",
                "updated_at": datetime.now(tz=timezone.utc).isoformat(),
            },
        )
    except Exception as exc:
        logger.error(
            "Failed to set enrichment_status='enriching' for business '%s': %s",
            business_id,
            exc,
            exc_info=True,
            extra={"task": "enrich_business", "business_id": business_id, "step": "init"},
        )
        raise  # Let Celery retry

    _update_redis_progress(job_id, 5, "Starting enrichment…")
    self.update_state(state="PROGRESS", meta={"progress": 5, "message": "Starting enrichment…"})
    _broadcast(broadcast_progress(job_id, 5, "Starting enrichment…"))

    try:
        # ------------------------------------------------------------------
        # Step 2: Fetch the business record
        # ------------------------------------------------------------------
        business = db.get_business(business_id)
        if business is None:
            raise ValueError(f"Business '{business_id}' not found in database")

        # Build form_data from the user-submitted fields stored in the record
        form_data: dict[str, Any] = {
            k: business.get(k)
            for k in (
                "company_name",
                "industry",
                "target_customer",   # stored as ideal_lead_profile equivalent
                "offerings",         # stored as primary_offerings text
                "website_url",
                "company_size",
                "geographic_focus",
                "additional_context",
            )
            if business.get(k) is not None
        }

        _update_redis_progress(job_id, 10, "Scraping web sources…")
        self.update_state(state="PROGRESS", meta={"progress": 10, "message": "Scraping web sources…"})
        _broadcast(broadcast_progress(job_id, 10, "Scraping website…"))

        # ------------------------------------------------------------------
        # Step 3: Scrape all sources in parallel (Req 4.1)
        # ------------------------------------------------------------------
        enrichment_service = EnrichmentService()

        logger.info(
            "Starting web scraping for business '%s'",
            business_id,
            extra={"task": "enrich_business", "business_id": business_id, "step": "scraping"},
        )

        raw_content: dict[str, str] = asyncio.run(
            enrichment_service.scrape_sources(business)
        )

        sources_with_content = [k for k, v in raw_content.items() if v]
        logger.info(
            "Scraping complete for business '%s'. Sources with content: %s",
            business_id,
            sources_with_content,
            extra={
                "task": "enrich_business",
                "business_id": business_id,
                "step": "scraping_complete",
                "sources": sources_with_content,
            },
        )

        _update_redis_progress(
            job_id,
            45,
            f"Scraped {len(sources_with_content)} source(s). Running AI analysis…",
        )
        self.update_state(
            state="PROGRESS",
            meta={
                "progress": 45,
                "message": f"Scraped {len(sources_with_content)} source(s). Running AI analysis…",
            },
        )
        _broadcast(broadcast_progress(
            job_id,
            45,
            f"Scraped {len(sources_with_content)} source(s). Analyzing with AI…",
        ))

        # ------------------------------------------------------------------
        # Step 4: LLM extraction (Req 6.1)
        # ------------------------------------------------------------------
        llm_service = LLMService()

        logger.info(
            "Starting LLM extraction for business '%s'",
            business_id,
            extra={"task": "enrich_business", "business_id": business_id, "step": "llm_extraction"},
        )

        profile: BusinessProfile = asyncio.run(
            llm_service.extract_business_data(raw_content, form_data)
        )

        logger.info(
            "LLM extraction complete for business '%s'. quality_score=%s",
            business_id,
            profile.quality_score,
            extra={
                "task": "enrich_business",
                "business_id": business_id,
                "step": "llm_complete",
                "quality_score": profile.quality_score,
            },
        )

        _update_redis_progress(job_id, 75, "AI analysis complete. Saving results…")
        self.update_state(
            state="PROGRESS",
            meta={"progress": 75, "message": "AI analysis complete. Saving results…"},
        )
        _broadcast(broadcast_progress(job_id, 75, "AI analysis complete. Saving results…"))

        # ------------------------------------------------------------------
        # Step 5: Store enriched data (Req 19.8)
        # ------------------------------------------------------------------
        update_payload = _build_business_update(profile)

        # Determine final status before persisting
        needs_followup = _needs_follow_up(profile)
        final_status = "pending_followup" if needs_followup else "completed"
        update_payload["enrichment_status"] = final_status
        update_payload["updated_at"] = datetime.now(tz=timezone.utc).isoformat()

        db.update_business(business_id, update_payload)

        logger.info(
            "Enrichment stored for business '%s'. final_status=%s, quality_score=%s",
            business_id,
            final_status,
            profile.quality_score,
            extra={
                "task": "enrich_business",
                "business_id": business_id,
                "step": "stored",
                "final_status": final_status,
                "quality_score": profile.quality_score,
            },
        )

        # ------------------------------------------------------------------
        # Step 6: Final progress update (Req 19.7, 19.8)
        # ------------------------------------------------------------------
        completion_message = (
            "Enrichment complete."
            if final_status == "completed"
            else "Enrichment complete — a few clarifying questions will help improve your profile."
        )
        _update_redis_progress(job_id, 100, completion_message, status="completed")
        self.update_state(
            state="SUCCESS",
            meta={
                "progress": 100,
                "message": completion_message,
                "status": final_status,
                "quality_score": profile.quality_score,
            },
        )

        result = {
            "status": final_status,
            "business_id": business_id,
            "quality_score": profile.quality_score,
            "sources_scraped": sources_with_content,
        }
        # Broadcast WebSocket completion event (Req 8.5)
        _broadcast(broadcast_completion(job_id, result))
        logger.info(
            "enrich_business task completed for '%s'",
            business_id,
            extra={"task": "enrich_business", "business_id": business_id, **result},
        )
        return result

    except SoftTimeLimitExceeded:
        # 50-minute soft limit reached — save partial state before hard kill (Req 19.5)
        logger.error(
            "Soft time limit exceeded for business '%s'; marking as failed",
            business_id,
            extra={
                "task": "enrich_business",
                "business_id": business_id,
                "step": "soft_time_limit",
            },
        )
        _update_redis_progress(job_id, 0, "Enrichment timed out.", status="failed")
        try:
            db.update_business(
                business_id,
                {
                    "enrichment_status": "failed",
                    "updated_at": datetime.now(tz=timezone.utc).isoformat(),
                },
            )
        except Exception:
            pass
        # Broadcast WebSocket failure event (Req 8.6)
        _broadcast(broadcast_failure(job_id, "Enrichment timed out."))
        raise  # Let Celery record the failure

    except Exception as exc:
        # ------------------------------------------------------------------
        # Step 7: Error handling (Req 19.9)
        # Mark as failed, log, and re-raise so Celery applies retry policy.
        # ------------------------------------------------------------------
        logger.error(
            "enrich_business task failed for business '%s': %s",
            business_id,
            exc,
            exc_info=True,
            extra={
                "task": "enrich_business",
                "business_id": business_id,
                "step": "error",
                "attempt": self.request.retries + 1,
                "error_type": type(exc).__name__,
                "error_detail": str(exc),
            },
        )

        _update_redis_progress(job_id, 0, f"Enrichment failed: {exc}", status="failed")

        # Only mark as permanently failed when retries are exhausted
        if self.request.retries >= self.max_retries:
            try:
                db.update_business(
                    business_id,
                    {
                        "enrichment_status": "failed",
                        "updated_at": datetime.now(tz=timezone.utc).isoformat(),
                    },
                )
            except Exception as db_exc:
                logger.error(
                    "Could not set enrichment_status='failed' for business '%s': %s",
                    business_id,
                    db_exc,
                    extra={"task": "enrich_business", "business_id": business_id},
                )
            # Broadcast failure only after retries exhausted (Req 8.6)
            _broadcast(broadcast_failure(job_id, str(exc)))

        raise  # Let Celery decide retry vs. final failure
