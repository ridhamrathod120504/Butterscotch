"""FastAPI dependency injection utilities"""

import logging
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.supabase import DatabaseService, get_db
from app.schemas.auth import UserResponse
from app.services.auth_service import decode_access_token

logger = logging.getLogger(__name__)

security = HTTPBearer()


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> UserResponse:
    """Validate the Bearer JWT and return the authenticated user.

    Raises HTTP 401 when the token is missing, malformed, or expired.

    Usage::

        @router.get("/me")
        async def me(user: Annotated[UserResponse, Depends(get_current_user)]):
            return user
    """
    token = credentials.credentials
    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id: str | None = payload.get("sub")
    email: str | None = payload.get("email")

    if user_id is None or email is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token payload is incomplete",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return UserResponse(
        id=user_id,
        email=email,
        name=payload.get("name"),
    )


def get_database() -> DatabaseService:
    """Dependency injection for database service.

    Usage::

        @router.get("/businesses")
        async def list_businesses(db: Annotated[DatabaseService, Depends(get_database)]):
            return db.get_workspace_businesses(workspace_id)
    """
    return get_db()
