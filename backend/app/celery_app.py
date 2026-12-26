"""Celery application configuration and initialization"""

import ssl
import time

from celery import Celery
from celery.signals import task_failure, task_postrun, task_prerun

from app.config import settings
from app.utils.logging import configure_logging, log_celery_task

configure_logging()
_task_start_times: dict[str, float] = {}

# Initialize Celery app
celery_app = Celery(
    "freedom_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.enrichment_tasks",
        "app.tasks.scraping_tasks",
        "app.tasks.test_tasks",
    ],
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    
    # Task execution settings
    task_track_started=True,
    task_time_limit=3600,  # 1 hour hard limit (Requirement 19.4)
    task_soft_time_limit=3000,  # 50 minutes soft limit (Requirement 19.5)
    
    # Worker settings
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    worker_concurrency=4,  # 4 concurrent workers (Requirement 19.3)
    
    # Task retry settings
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_default_retry_delay=60,  # 60 seconds
    task_max_retries=2,  # Retry up to 2 times (Requirement 19.10)
    
    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    result_persistent=True,
    
    # Task routing
    task_routes={
        "app.tasks.enrichment_tasks.*": {"queue": "enrichment"},
        "app.tasks.scraping_tasks.*": {"queue": "scraping"},
    },
    # Upstash / TLS Redis support when using rediss:// URLs
    **(
        {"broker_use_ssl": {"ssl_cert_reqs": ssl.CERT_REQUIRED}}
        if settings.CELERY_BROKER_URL.startswith("rediss://")
        else {}
    ),
    **(
        {"redis_backend_use_ssl": {"ssl_cert_reqs": ssl.CERT_REQUIRED}}
        if settings.CELERY_RESULT_BACKEND.startswith("rediss://")
        else {}
    ),
    
    # Queue configuration
    task_default_queue="default",
    task_queues={
        "default": {
            "exchange": "default",
            "routing_key": "default",
        },
        "enrichment": {
            "exchange": "enrichment",
            "routing_key": "enrichment",
        },
        "scraping": {
            "exchange": "scraping",
            "routing_key": "scraping",
        },
    },
)

# Auto-discover tasks from tasks module
celery_app.autodiscover_tasks(["app.tasks"])


# Event handlers for task lifecycle
@celery_app.task(bind=True)
def debug_task(self):
    """Debug task for testing Celery setup"""
    return f"Request: {self.request!r}"


@task_prerun.connect
def _on_task_prerun(task_id=None, task=None, **_kwargs):
    if task_id:
        _task_start_times[task_id] = time.perf_counter()
    log_celery_task(
        task_id=str(task_id or ""),
        task_name=getattr(task, "name", "unknown"),
        status="started",
    )


@task_postrun.connect
def _on_task_postrun(task_id=None, task=None, state=None, **_kwargs):
    start = _task_start_times.pop(str(task_id or ""), None)
    duration_ms = (time.perf_counter() - start) * 1000 if start is not None else None
    log_celery_task(
        task_id=str(task_id or ""),
        task_name=getattr(task, "name", "unknown"),
        status=str(state or "completed").lower(),
        duration_ms=duration_ms,
    )


@task_failure.connect
def _on_task_failure(task_id=None, sender=None, exception=None, **_kwargs):
    start = _task_start_times.pop(str(task_id or ""), None)
    duration_ms = (time.perf_counter() - start) * 1000 if start is not None else None
    log_celery_task(
        task_id=str(task_id or ""),
        task_name=getattr(sender, "name", "unknown"),
        status="failed",
        duration_ms=duration_ms,
        error=exception if isinstance(exception, Exception) else None,
    )

