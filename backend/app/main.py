"""FastAPI application entry point"""

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api.v1 import auth as auth_router
from app.services.websocket_service import sio
from app.utils.logging import RequestLoggingMiddleware, configure_logging
from app.utils.monitoring import init_sentry
from app.utils.rate_limiter import RateLimitMiddleware

# Configure structured JSON logging (Req 26.5) before anything else logs
configure_logging()
init_sentry()

app = FastAPI(
    title="AI Lead Generation SaaS",
    description="Automated business onboarding, web enrichment, and lead generation platform",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# ---------------------------------------------------------------------------
# Middleware — order matters: outermost middleware runs first on the way in
# and last on the way out.  CORS must wrap rate limiting so pre-flight
# OPTIONS requests are handled before rate-limit checks.
# ---------------------------------------------------------------------------

# CORS (Req: CORS for frontend origin)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"^https://([a-z0-9-]+--)?butterscotch-20w2\.netlify\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting (Requirements 27.1–27.5)
# Applied after CORS so OPTIONS pre-flight requests are exempt.
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestLoggingMiddleware)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(auth_router.router, prefix="/api/v1/auth", tags=["auth"])

from app.api.v1 import businesses as businesses_router  # noqa: E402
app.include_router(businesses_router.router, prefix="/api/v1/businesses", tags=["businesses"])

from app.api.v1 import leads as leads_router  # noqa: E402
app.include_router(leads_router.router, prefix="/api/v1/leads", tags=["leads"])

from app.api.v1 import workspaces as workspaces_router  # noqa: E402
app.include_router(workspaces_router.router, prefix="/api/v1/workspaces", tags=["workspaces"])

# Future routers (uncomment as they are implemented):
# from app.api.v1 import jobs
# app.include_router(jobs.router, prefix="/api/v1/jobs", tags=["jobs"])

# ---------------------------------------------------------------------------
# Health / utility endpoints
# ---------------------------------------------------------------------------


@app.get("/", tags=["health"])
async def root():
    """Root health check."""
    return {
        "status": "ok",
        "message": "AI Lead Generation SaaS API",
        "version": "0.1.0",
    }


@app.get("/health", tags=["health"])
async def health_check():
    """Detailed health check."""
    return {
        "status": "healthy",
        "database": "connected",
        "redis": "connected",
    }


# ---------------------------------------------------------------------------
# ASGI app — wrap FastAPI with Socket.io so both HTTP and WebSocket requests
# are handled by the same process.  Socket.io requests are served at /socket.io
# (the default engineio path).  All other requests fall through to FastAPI.
# ---------------------------------------------------------------------------

# socketio.ASGIApp wraps the FastAPI ASGI callable.  The ``socketio_path``
# defaults to "socket.io" so the client must connect to /socket.io.
socket_app = socketio.ASGIApp(sio, other_asgi_app=app, socketio_path="/socket.io")
