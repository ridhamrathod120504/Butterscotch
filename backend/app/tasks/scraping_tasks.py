"""Celery task for multi-source lead scraping, validation, scoring, and storage.

Orchestrates the end-to-end lead generation pipeline:
  1. Mark batch as "running" and emit initial progress (Req 19.6, 19.7)
  2. Execute scrapers (Google Maps, JustDial, IndiaMART, LinkedIn) in parallel
     and continue if an individual source fails (Req 11.1, 11.2, 11.9)
  3. Validate each scraped lead (email, phone, website)
  4. Score each lead (0-100), assign tier, and filter below minimum_score
  5. Deduplicate within the batch and against existing CRM leads
  6. Store unique leads in Supabase with batch tracking
  7. Broadcast progress every ~10 seconds and completion/failure via WebSocket

Requirements covered: 11.1, 11.2, 11.9, 19.6, 19.7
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
from app.scrapers.base_scraper import RawLead, SearchQuery
from app.scrapers.google_maps_scraper import GoogleMapsScraper
from app.scrapers.indiamart_scraper import IndiaMARTScraper
from app.scrapers.justdial_scraper import JustDialScraper
from app.scrapers.linkedin_scraper import LinkedInScraper
from app.services.cost_service import (
    BudgetExceededError,
    CostTracker,
    TRIAL_BUDGET_LIMIT_USD,
)
from app.services.scoring_service import (
    BusinessProfile as ScoringBusinessProfile,
    Lead as ScoringLead,
    ScoringRules,
    assign_lead_tier,
    calculate_lead_score,
    filter_leads_by_threshold,
)
from app.services.validation_service import validate_lead
from app.services.websocket_service import (
    broadcast_completion,
    broadcast_failure,
    broadcast_progress,
)
from app.utils.fingerprint import deduplicate_leads

logger = logging.getLogger(__name__)

_PROGRESS_TTL = 7200  # 2 hours
_PROGRESS_INTERVAL_SECONDS = 10.0
_DEFAULT_MIN_SCORE = 60
_DEFAULT_TARGET_COUNT = 100


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _broadcast(coro: Any) -> None:
    """Run an async WebSocket broadcast from synchronous Celery task code."""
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
    """Persist progress metadata to Redis for status polling (Req 19.7)."""
    if not job_id:
        return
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
        logger.warning("Failed to update Redis progress for job '%s': %s", job_id, exc)


def _emit_progress(job_id: str, progress: int, message: str) -> None:
    """Update both Redis and WebSocket subscribers with current progress."""
    _update_redis_progress(job_id, progress, message, status="in_progress")
    if job_id:
        _broadcast(broadcast_progress(job_id, progress, message))


def _build_search_queries(
    business: dict[str, Any],
    settings: dict[str, Any],
    strategy: dict[str, Any] | None,
) -> dict[str, list[SearchQuery]]:
    """Build per-source SearchQuery lists from strategy or business+settings."""
    per_source: dict[str, list[SearchQuery]] = {
        "google_maps": [],
        "justdial": [],
        "indiamart": [],
        "linkedin": [],
    }
    target_count = int(settings.get("target_count") or _DEFAULT_TARGET_COUNT)
    per_source_limit = max(10, target_count // 2)

    if strategy and isinstance(strategy.get("search_queries"), list):
        for item in strategy["search_queries"]:
            if not isinstance(item, dict):
                continue
            source = str(item.get("source", "")).lower()
            if source in per_source and item.get("query"):
                per_source[source].append(
                    SearchQuery(
                        keywords=str(item["query"]),
                        location=str(item.get("location") or ""),
                        limit=per_source_limit,
                    )
                )
        if any(per_source.values()):
            return per_source

    inclusions = settings.get("industry_inclusions") or []
    keywords = (
        str(inclusions[0])
        if inclusions
        else str(business.get("industry") or "business")
    )
    geo_filters = settings.get("geographic_filters") or business.get("geographic_focus") or [""]
    location = str(geo_filters[0]) if geo_filters else ""

    default_query = SearchQuery(
        keywords=keywords,
        location=location,
        limit=per_source_limit,
    )
    for source in per_source:
        per_source[source].append(default_query)
    return per_source


async def _run_scraper_for_source(
    source_name: str,
    scraper: Any,
    queries: list[SearchQuery],
) -> tuple[list[RawLead], list[str]]:
    """Execute all queries for one scraper source, isolating failures (Req 11.9)."""
    collected: list[RawLead] = []
    errors: list[str] = []
    for query in queries:
        try:
            results = await scraper.search(query)
            if results:
                collected.extend(results)
        except Exception as exc:  # noqa: BLE001
            msg = f"{source_name} ({query.keywords}): {exc}"
            errors.append(msg)
            logger.error(
                "Scraper '%s' failed for query=%r: %s",
                source_name,
                query.keywords,
                exc,
            )
    return collected, errors


async def _scrape_all_sources_parallel(
    queries_by_source: dict[str, list[SearchQuery]],
    job_id: str,
) -> tuple[list[RawLead], list[str]]:
    """Run all 4 scrapers concurrently with periodic 10s WebSocket progress."""
    scrapers: dict[str, Any] = {
        "google_maps": GoogleMapsScraper(),
        "justdial": JustDialScraper(),
        "indiamart": IndiaMARTScraper(),
    }
    linkedin_scraper = LinkedInScraper()
    if linkedin_scraper._session_path.exists():
        scrapers["linkedin"] = linkedin_scraper
    else:
        logger.info("Skipping LinkedInScraper: no saved session at %s", linkedin_scraper._session_path)

    stop_heartbeat = asyncio.Event()

    async def _progress_heartbeat() -> None:
        progress = 20
        while not stop_heartbeat.is_set():
            try:
                await asyncio.wait_for(
                    stop_heartbeat.wait(),
                    timeout=_PROGRESS_INTERVAL_SECONDS,
                )
            except asyncio.TimeoutError:
                progress = min(55, progress + 10)
                _update_redis_progress(
                    job_id,
                    progress,
                    "Scraping leads across sources...",
                    status="in_progress",
                )
                if job_id:
                    await broadcast_progress(
                        job_id,
                        progress,
                        "Scraping leads across sources...",
                    )

    heartbeat_task = asyncio.create_task(_progress_heartbeat())
    results: list[Any] = []
    try:
        # Run sequentially to keep peak memory under 512MB on single-container free tier
        for source, scraper in scrapers.items():
            queries = queries_by_source.get(source)
            if not queries:
                continue
            try:
                results.append(await _run_scraper_for_source(source, scraper, queries))
            except Exception as exc:  # noqa: BLE001
                results.append(exc)
    finally:
        stop_heartbeat.set()
        await heartbeat_task

    all_leads: list[RawLead] = []
    all_errors: list[str] = []
    for res in results:
        if isinstance(res, Exception):
            all_errors.append(str(res))
            logger.error("Parallel scraper task raised exception: %s", res)
        elif isinstance(res, tuple):
            leads_part, errors_part = res
            all_leads.extend(leads_part)
            all_errors.extend(errors_part)
    return all_leads, all_errors


def _raw_lead_to_dict(raw: RawLead | dict[str, Any]) -> dict[str, Any]:
    """Normalize a RawLead model or dict into a plain mutable dict."""
    if isinstance(raw, dict):
        return dict(raw)
    return raw.model_dump()


def _validate_and_score_leads(
    raw_leads: list[RawLead | dict[str, Any]],
    business: dict[str, Any],
    settings: dict[str, Any],
) -> list[dict[str, Any]]:
    """Validate, score, assign tier, and filter leads below minimum_score."""
    min_score = int(settings.get("minimum_score") or _DEFAULT_MIN_SCORE)
    require_email = bool(settings.get("require_email", False))
    require_phone = bool(settings.get("require_phone", False))
    require_linkedin = bool(settings.get("require_linkedin", False))

    profile = ScoringBusinessProfile(
        target_industries=list(
            settings.get("industry_inclusions")
            or business.get("target_industries")
            or []
        ),
        geographic_focus=list(
            settings.get("geographic_filters")
            or business.get("geographic_focus")
            or []
        ),
        target_company_size=business.get("company_size"),
    )
    rules = ScoringRules(min_score=min_score)

    scored_leads: list[dict[str, Any]] = []
    for raw in raw_leads:
        lead_dict = _raw_lead_to_dict(raw)
        validation = validate_lead(lead_dict)

        if require_email and not validation.email_valid:
            continue
        if require_phone and not validation.phone_valid:
            continue
        if require_linkedin and not lead_dict.get("linkedin_url"):
            continue

        scoring_input = ScoringLead(
            company_name=lead_dict.get("company_name"),
            phone=lead_dict.get("phone"),
            email=lead_dict.get("email"),
            industry=lead_dict.get("industry"),
            website=lead_dict.get("website"),
            linkedin_url=lead_dict.get("linkedin_url"),
            contact_person=lead_dict.get("contact_person"),
            city=lead_dict.get("city"),
            company_size=lead_dict.get("company_size"),
            email_valid=validation.email_valid,
            phone_valid=validation.phone_valid,
            website_active=validation.website_active,
        )
        score = calculate_lead_score(scoring_input, profile, rules)
        tier = assign_lead_tier(score)

        lead_dict["email_valid"] = validation.email_valid
        lead_dict["phone_valid"] = validation.phone_valid
        lead_dict["website_active"] = validation.website_active
        lead_dict["data_completeness"] = validation.data_completeness
        lead_dict["score"] = score
        lead_dict["quality_score"] = score
        lead_dict["lead_tier"] = tier
        scored_leads.append(lead_dict)

    return filter_leads_by_threshold(scored_leads, min_score=min_score)


def _prepare_lead_records(
    unique_leads: list[dict[str, Any]],
    business_id: str,
    batch_id: str,
    validated_at: str | None = None,
) -> list[dict[str, Any]]:
    """Format deduplicated leads for insertion into the ``leads`` table.

    Column names match ``backend/database/schema.sql``.  ``search_vector`` is a
    PostgreSQL ``GENERATED ALWAYS AS ... STORED`` column and is intentionally
    omitted from INSERT payloads.
    """
    ts = validated_at or datetime.now(tz=timezone.utc).isoformat()
    records: list[dict[str, Any]] = []
    for lead in unique_leads:
        score = int(lead.get("lead_score") or lead.get("quality_score") or lead.get("score") or 0)
        records.append(
            {
                "business_id": business_id,
                "generation_batch_id": batch_id or None,
                "company_name": lead.get("company_name"),
                "contact_person_name": (
                    lead.get("contact_person_name") or lead.get("contact_person")
                ),
                "email": lead.get("email"),
                "phone": lead.get("phone"),
                "website": lead.get("website"),
                "linkedin_url": lead.get("linkedin_url"),
                "address": lead.get("address"),
                "city": lead.get("city"),
                "state": lead.get("state"),
                "country": lead.get("country") or "India",
                "industry": lead.get("industry"),
                "company_size": lead.get("company_size"),
                "source": lead.get("source") or "unknown",
                "source_url": lead.get("source_url"),
                "email_valid": bool(lead.get("email_valid", False)),
                "phone_valid": bool(lead.get("phone_valid", False)),
                "website_active": bool(lead.get("website_active", False)),
                "data_completeness": int(lead.get("data_completeness") or 0),
                "lead_score": score,
                "lead_tier": lead.get("lead_tier") or assign_lead_tier(score),
                "fingerprint": lead.get("fingerprint"),
                "pipeline_stage": "new",
                "validated_at": ts,
            }
        )
    return records


def store_lead_batch(
    db: Any,
    *,
    business_id: str,
    batch_id: str | None,
    unique_leads: list[dict[str, Any]],
    total_leads_found: int,
    total_leads_valid: int,
    started_at: datetime,
    completed_at: datetime | None = None,
    errors: list[str] | None = None,
    strategy_used: dict[str, Any] | None = None,
    settings_used: dict[str, Any] | None = None,
    cost_tracker: CostTracker | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Store unique leads in ``leads`` and record batch metrics (Req 18.5-18.9, 23.1-23.8)."""
    end_ts = completed_at or datetime.now(tz=timezone.utc)
    duration_seconds = max(0, int((end_ts - started_at).total_seconds()))

    records = _prepare_lead_records(
        unique_leads=unique_leads,
        business_id=business_id,
        batch_id=batch_id or "",
        validated_at=end_ts.isoformat(),
    )
    stored = db.bulk_create_leads(records) if records else []

    scores = [
        int(r.get("lead_score", 0))
        for r in (stored if stored else records)
        if r.get("lead_score") is not None
    ]
    average_lead_score = round(sum(scores) / len(scores), 2) if scores else 0.0
    total_leads_stored = len(stored)
    total_leads_duplicates = max(0, total_leads_valid - len(unique_leads))

    tracker = cost_tracker or CostTracker()
    cost_usd = tracker.total_cost_usd
    cost_per_lead = tracker.cost_per_lead(total_leads_stored)

    batch_metrics: dict[str, Any] = {
        "status": "completed",
        "total_leads_found": total_leads_found,
        "total_leads_valid": total_leads_valid,
        "total_leads_stored": total_leads_stored,
        "total_leads_duplicates": total_leads_duplicates,
        "average_lead_score": average_lead_score,
        "started_at": started_at.isoformat(),
        "completed_at": end_ts.isoformat(),
        "duration_seconds": duration_seconds,
        "cost_usd": cost_usd,
        "errors": errors or [],
    }
    if strategy_used is not None:
        batch_metrics["strategy_used"] = strategy_used
    if settings_used is not None:
        batch_metrics["settings_used"] = settings_used

    if batch_id:
        try:
            db.update_batch(batch_id, batch_metrics)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to update batch %s metrics: %s", batch_id, exc)
    elif business_id:
        try:
            created = db.create_batch({"business_id": business_id, **batch_metrics})
            if isinstance(created, dict) and created.get("id"):
                batch_metrics["id"] = created["id"]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to create batch metrics for %s: %s", business_id, exc)

    return stored, batch_metrics


# ---------------------------------------------------------------------------
# Celery task
# ---------------------------------------------------------------------------


@celery_app.task(
    bind=True,
    name="app.tasks.scraping_tasks.scrape_leads",
    queue="scraping",
    max_retries=2,
    time_limit=3600,
    soft_time_limit=3000,
    autoretry_for=(ConnectionError, TimeoutError, OSError),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=False,
)
def scrape_leads(
    self: Any,
    batch_id: str | None = None,
    business_id: str | None = None,
    settings: dict[str, Any] | None = None,
    *,
    job_id: str | None = None,
    strategy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Scrape, validate, score, deduplicate, and store leads for a batch."""
    req_id = getattr(getattr(self, "request", None), "id", None)
    effective_job_id = job_id or req_id or batch_id or ""
    effective_batch_id = batch_id or effective_job_id
    effective_settings = settings or (
        strategy.get("settings") if isinstance(strategy, dict) else None
    ) or {}
    effective_business_id = business_id or (
        strategy.get("business_id") if isinstance(strategy, dict) else None
    ) or ""

    db = DatabaseService()
    started_at = datetime.now(tz=timezone.utc)
    is_trial = effective_settings.get("is_trial", True)
    cost_tracker = CostTracker(
        budget_limit_usd=TRIAL_BUDGET_LIMIT_USD if is_trial else None
    )

    try:
        cost_tracker.assert_within_budget()
        if effective_batch_id:
            try:
                db.update_batch(
                    effective_batch_id,
                    {"status": "in_progress", "started_at": started_at.isoformat()},
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Failed to mark batch %s in_progress: %s", effective_batch_id, exc
                )

        _emit_progress(effective_job_id, 10, "Initializing lead generation...")

        business: dict[str, Any] = {}
        if effective_business_id:
            business = db.get_business(effective_business_id) or {}

        queries_by_source = _build_search_queries(
            business=business,
            settings=effective_settings,
            strategy=strategy,
        )

        _emit_progress(effective_job_id, 20, "Scraping leads across sources...")
        loop = asyncio.new_event_loop()
        try:
            raw_leads, scraper_errors = loop.run_until_complete(
                _scrape_all_sources_parallel(queries_by_source, effective_job_id)
            )
        finally:
            loop.close()

        _emit_progress(effective_job_id, 65, "Validating and scoring leads...")
        cost_tracker.assert_within_budget()
        qualified_leads = _validate_and_score_leads(
            raw_leads=raw_leads,
            business=business,
            settings=effective_settings,
        )

        _emit_progress(effective_job_id, 80, "Deduplicating leads...")
        unique_leads = deduplicate_leads(
            new_leads=qualified_leads,
            business_id=effective_business_id,
            db=db,
        )

        _emit_progress(effective_job_id, 90, "Storing leads in CRM...")
        stored, batch_metrics = store_lead_batch(
            db,
            business_id=effective_business_id,
            batch_id=effective_batch_id or None,
            unique_leads=unique_leads,
            total_leads_found=len(raw_leads),
            total_leads_valid=len(qualified_leads),
            started_at=started_at,
            errors=scraper_errors,
            strategy_used=strategy,
            settings_used=effective_settings,
            cost_tracker=cost_tracker,
        )

        summary = {
            "job_id": effective_job_id,
            "batch_id": effective_batch_id,
            "business_id": effective_business_id,
            "scraped_count": len(raw_leads),
            "qualified_count": len(qualified_leads),
            "stored_count": len(stored),
            "average_lead_score": batch_metrics["average_lead_score"],
            "duration_seconds": batch_metrics["duration_seconds"],
            "cost_usd": batch_metrics["cost_usd"],
            "cost_per_lead": cost_tracker.cost_per_lead(len(stored)),
            "errors": scraper_errors,
            "status": "completed",
        }
        _update_redis_progress(
            effective_job_id, 100, "Lead generation complete", status="completed"
        )
        if effective_job_id:
            _broadcast(broadcast_completion(effective_job_id, summary))
        return summary

    except BudgetExceededError as exc:
        logger.warning("Lead generation budget exceeded for job %s: %s", effective_job_id, exc)
        if effective_batch_id:
            try:
                db.update_batch(
                    effective_batch_id,
                    {"status": "failed", "cost_usd": cost_tracker.total_cost_usd},
                )
            except Exception:  # noqa: BLE001
                pass
        _update_redis_progress(effective_job_id, 0, str(exc), status="failed")
        if effective_job_id:
            _broadcast(broadcast_failure(effective_job_id, str(exc)))
        raise
    except SoftTimeLimitExceeded as exc:
        logger.error("scrape_leads soft time limit exceeded for job %s", effective_job_id)
        if effective_batch_id:
            try:
                db.update_batch(effective_batch_id, {"status": "failed"})
            except Exception:  # noqa: BLE001
                pass
        _update_redis_progress(
            effective_job_id, 0, "Lead generation timed out", status="failed"
        )
        if effective_job_id:
            _broadcast(broadcast_failure(effective_job_id, str(exc)))
        raise

    except Exception as exc:
        logger.error(
            "scrape_leads failed for job %s: %s",
            effective_job_id,
            exc,
            exc_info=True,
        )
        if effective_batch_id:
            try:
                db.update_batch(effective_batch_id, {"status": "failed"})
            except Exception:  # noqa: BLE001
                pass
        _update_redis_progress(
            effective_job_id, 0, f"Lead generation failed: {exc}", status="failed"
        )
        if effective_job_id:
            _broadcast(broadcast_failure(effective_job_id, str(exc)))
        raise
