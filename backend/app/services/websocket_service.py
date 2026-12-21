"""Socket.io WebSocket service for real-time enrichment progress updates.

Provides:
- A shared ``AsyncServer`` instance (``sio``) backed by the Redis message
  queue so that Celery workers running in a separate process can broadcast
  events to browser clients connected to the web server process.
- Event handlers: ``subscribe_job``, ``unsubscribe_job``
  - ``subscribe_job``: joins the socket to a room named after the job_id so
    that broadcasts are delivered only to interested clients.
  - ``unsubscribe_job``: leaves the room, stopping further event delivery.
- Broadcast helpers called from enrichment tasks (Req 8.1–8.6):
  - ``broadcast_progress``: emits ``job_progress`` every ~10 s (Req 8.2)
  - ``broadcast_completion``: emits ``job_complete`` on success (Req 8.5)
  - ``broadcast_failure``: emits ``job_failed`` on error (Req 8.6)

The ``sio`` server is created with ``async_mode='asgi'`` and wrapped into an
ASGI sub-app by ``main.py``.
"""

from __future__ import annotations

import logging
from typing import Any

import socketio

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Server setup
# ---------------------------------------------------------------------------

# Use AsyncRedisManager so Celery workers (separate processes) can emit events
# to clients connected to the ASGI web process (Req 8.1).
_manager = socketio.AsyncRedisManager(settings.REDIS_URL)

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
    client_manager=_manager,
    logger=False,         # keep our own structured logger
    engineio_logger=False,
)

# ---------------------------------------------------------------------------
# Connection lifecycle
# ---------------------------------------------------------------------------


@sio.event
async def connect(sid: str, environ: dict, auth: Any = None) -> None:  # noqa: ARG001
    """Log new socket connections."""
    logger.info("WebSocket client connected: sid=%s", sid)


@sio.event
async def disconnect(sid: str) -> None:
    """Log disconnections."""
    logger.info("WebSocket client disconnected: sid=%s", sid)


# ---------------------------------------------------------------------------
# Job room management
# ---------------------------------------------------------------------------


@sio.event
async def subscribe_job(sid: str, data: dict) -> dict:
    """Join the room for a specific job_id to receive progress updates.

    Parameters
    ----------
    data:
        Dict with ``job_id`` key.

    Returns
    -------
    dict
        Acknowledgement with ``status`` and ``job_id``.
    """
    job_id: str | None = data.get("job_id") if isinstance(data, dict) else None
    if not job_id:
        logger.warning("subscribe_job called without job_id from sid=%s", sid)
        return {"status": "error", "message": "job_id is required"}

    await sio.enter_room(sid, room=f"job:{job_id}")
    logger.info("sid=%s subscribed to job:%s", sid, job_id)
    return {"status": "subscribed", "job_id": job_id}


@sio.event
async def unsubscribe_job(sid: str, data: dict) -> dict:
    """Leave the room for a specific job_id, stopping progress event delivery.

    Parameters
    ----------
    data:
        Dict with ``job_id`` key.

    Returns
    -------
    dict
        Acknowledgement with ``status`` and ``job_id``.
    """
    job_id: str | None = data.get("job_id") if isinstance(data, dict) else None
    if not job_id:
        logger.warning("unsubscribe_job called without job_id from sid=%s", sid)
        return {"status": "error", "message": "job_id is required"}

    await sio.leave_room(sid, room=f"job:{job_id}")
    logger.info("sid=%s unsubscribed from job:%s", sid, job_id)
    return {"status": "unsubscribed", "job_id": job_id}


# ---------------------------------------------------------------------------
# Broadcast helpers (called from Celery workers via Redis pub/sub)
# ---------------------------------------------------------------------------


async def broadcast_progress(
    job_id: str,
    progress: int,
    message: str,
    status: str = "in_progress",
) -> None:
    """Emit a ``job_progress`` event to all clients subscribed to *job_id*.

    Called ~every 10 s during enrichment (Req 8.2).  Also carries the current
    step label so the UI can display descriptive status messages (Req 8.4).

    Parameters
    ----------
    job_id:
        Celery task / job identifier.
    progress:
        Integer 0–100 representing completion percentage.
    message:
        Human-readable step description (e.g. "Scraping website…").
    status:
        Machine-readable status string (default: ``"in_progress"``).
    """
    payload = {
        "job_id": job_id,
        "progress": progress,
        "message": message,
        "status": status,
    }
    logger.debug("Broadcasting job_progress for job=%s progress=%s", job_id, progress)
    await sio.emit("job_progress", payload, room=f"job:{job_id}")


async def broadcast_completion(job_id: str, result: dict[str, Any]) -> None:
    """Emit a ``job_complete`` event when enrichment finishes successfully (Req 8.5).

    Parameters
    ----------
    job_id:
        Celery task / job identifier.
    result:
        Result summary dict (e.g. ``{"status": "completed", "quality_score": 85}``).
    """
    payload = {
        "job_id": job_id,
        "status": "completed",
        "result": result,
    }
    logger.info("Broadcasting job_complete for job=%s", job_id)
    await sio.emit("job_complete", payload, room=f"job:{job_id}")


async def broadcast_failure(job_id: str, error: str) -> None:
    """Emit a ``job_failed`` event when enrichment fails (Req 8.6).

    Parameters
    ----------
    job_id:
        Celery task / job identifier.
    error:
        Human-readable error description.
    """
    payload = {
        "job_id": job_id,
        "status": "failed",
        "error": error,
    }
    logger.error("Broadcasting job_failed for job=%s error=%s", job_id, error)
    await sio.emit("job_failed", payload, room=f"job:{job_id}")
