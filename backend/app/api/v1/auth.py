"""Authentication API endpoints: /api/v1/auth"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    SignupRequest,
    SuccessResponse,
    TokenResponse,
)
from app.services.auth_service import AuthService

logger = logging.getLogger(__name__)

router = APIRouter()
security = HTTPBearer()

# ---------------------------------------------------------------------------
# Dependency: validated token payload
# ---------------------------------------------------------------------------


def _get_token_payload(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> dict:
    """Extract and validate the Bearer JWT; return its decoded payload."""
    svc = AuthService()
    payload = svc.verify_token(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


# ---------------------------------------------------------------------------
# POST /signup
# ---------------------------------------------------------------------------


@router.post(
    "/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user account",
)
async def signup(body: SignupRequest) -> TokenResponse:
    """
    Create a new user account via Supabase Auth and return a JWT.

    - Enforces password policy (Req 1.5): 8+ chars, uppercase, lowercase, digit.
    - Issues a JWT that expires after 30 minutes (Req 1.3).
    """
    svc = AuthService()
    try:
        token, expires_in, user = svc.sign_up(
            email=body.email,
            password=body.password,
            name=body.name,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        logger.error("Signup failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service temporarily unavailable",
        ) from exc

    # Ensure every new user starts with a default workspace (Req 2.1)
    try:
        from app.db.supabase import DatabaseService  # noqa: PLC0415

        db = DatabaseService()
        if not db.get_user_workspaces(user.id):
            ws = db.create_workspace("My Workspace", user.id)
            if not db.is_workspace_member(ws["id"], user.id):
                db.add_workspace_member(ws["id"], user.id, "owner")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Default workspace setup on signup skipped: %s", exc)

    return TokenResponse(token=token, expires_in=expires_in, user=user)


# ---------------------------------------------------------------------------
# POST /login
# ---------------------------------------------------------------------------


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and obtain a JWT",
)
async def login(body: LoginRequest) -> TokenResponse:
    """
    Authenticate with email + password via Supabase Auth and return a JWT.

    Returns HTTP 401 for invalid credentials — the error message is kept
    generic to avoid leaking whether an email is registered.
    """
    svc = AuthService()
    try:
        token, expires_in, user = svc.login(
            email=body.email,
            password=body.password,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except RuntimeError as exc:
        logger.error("Login failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service temporarily unavailable",
        ) from exc

    return TokenResponse(token=token, expires_in=expires_in, user=user)


# ---------------------------------------------------------------------------
# POST /logout
# ---------------------------------------------------------------------------


@router.post(
    "/logout",
    response_model=SuccessResponse,
    summary="Invalidate the current session",
)
async def logout(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    _payload: Annotated[dict, Depends(_get_token_payload)],
) -> SuccessResponse:
    """
    Sign the user out of Supabase (invalidates server-side session).

    The client must discard its JWT after calling this endpoint; application
    tokens are stateless so server-side sign-out is the primary revocation
    mechanism.
    """
    svc = AuthService()
    try:
        svc.logout(credentials.credentials)
    except RuntimeError as exc:
        logger.error("Logout error: %s", exc)
        # Return success anyway; the client should discard its token
    return SuccessResponse(success=True, message="Logged out successfully")


# ---------------------------------------------------------------------------
# POST /refresh
# ---------------------------------------------------------------------------


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh the JWT access token",
)
async def refresh(
    payload: Annotated[dict, Depends(_get_token_payload)],
) -> TokenResponse:
    """
    Issue a new JWT from a currently-valid token.

    The existing token must still be valid (not expired) to receive a
    replacement; this prevents indefinite silent renewal.
    """
    svc = AuthService()
    token, expires_in, user = svc.refresh_token(payload)
    return TokenResponse(token=token, expires_in=expires_in, user=user)


# ---------------------------------------------------------------------------
# POST /forgot-password
# ---------------------------------------------------------------------------


@router.post(
    "/forgot-password",
    response_model=SuccessResponse,
    summary="Send a password reset email",
)
async def forgot_password(body: ForgotPasswordRequest) -> SuccessResponse:
    """
    Trigger a Supabase Auth password reset email (Req 1.4).

    Always returns success to avoid leaking whether the email is registered.
    """
    svc = AuthService()
    try:
        svc.send_password_reset(email=body.email)
    except RuntimeError as exc:
        logger.error("Password reset error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service temporarily unavailable",
        ) from exc

    return SuccessResponse(
        success=True,
        message="If that email is registered you will receive a reset link shortly",
    )
