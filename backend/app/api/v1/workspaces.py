"""Workspace management API endpoints: /api/v1/workspaces

Requirements covered: 2.1–2.7
"""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.db.supabase import DatabaseService
from app.dependencies import get_current_user, get_database
from app.schemas.auth import UserResponse
from app.schemas.workspace import WorkspaceCreateRequest, WorkspaceInviteRequest

logger = logging.getLogger(__name__)

router = APIRouter()


def _format_user_workspaces(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten ``workspace_members`` + ``workspaces`` join rows for the API."""
    workspaces: list[dict[str, Any]] = []
    for row in rows:
        ws = row.get("workspaces") or {}
        if isinstance(ws, list):
            ws = ws[0] if ws else {}
        ws_id = ws.get("id") or row.get("workspace_id")
        if not ws_id:
            continue
        workspaces.append(
            {
                "id": ws_id,
                "name": ws.get("name", "Workspace"),
                "owner_id": ws.get("owner_id"),
                "role": row.get("role", "member"),
                "created_at": ws.get("created_at"),
            }
        )
    return workspaces


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    summary="List workspaces for the authenticated user",
)
async def list_workspaces(
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Return user's workspaces, creating a default workspace if none exist (Req 2.1)."""
    rows = db.get_user_workspaces(current_user.id)
    workspaces = _format_user_workspaces(rows)

    if not workspaces:
        created = db.create_workspace("My Workspace", current_user.id)
        if not db.is_workspace_member(created["id"], current_user.id):
            db.add_workspace_member(created["id"], current_user.id, "owner")
        workspaces = [
            {
                "id": created["id"],
                "name": created["name"],
                "owner_id": created.get("owner_id", current_user.id),
                "role": "owner",
                "created_at": created.get("created_at"),
            }
        ]

    return {"workspaces": workspaces}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Create a new workspace",
)
async def create_workspace(
    body: WorkspaceCreateRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Create an additional workspace with a unique name (Req 2.2)."""
    existing = _format_user_workspaces(db.get_user_workspaces(current_user.id))
    if any(ws["name"].lower() == body.name.lower() for ws in existing):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A workspace with this name already exists",
        )

    created = db.create_workspace(body.name, current_user.id)
    if not db.is_workspace_member(created["id"], current_user.id):
        db.add_workspace_member(created["id"], current_user.id, "owner")

    return {
        "workspace": {
            "id": created["id"],
            "name": created["name"],
            "owner_id": created.get("owner_id", current_user.id),
            "role": "owner",
            "created_at": created.get("created_at"),
        }
    }


@router.get(
    "/{workspace_id}",
    status_code=status.HTTP_200_OK,
    summary="Get workspace details and members",
)
async def get_workspace_detail(
    workspace_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Return workspace metadata and members if the user is a member (Req 2.3)."""
    workspace = db.get_workspace(workspace_id)
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        )

    role = db.get_workspace_member_role(workspace_id, current_user.id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this workspace",
        )

    members = db.get_workspace_members(workspace_id)
    return {
        "workspace": workspace,
        "role": role,
        "members": members,
    }


@router.post(
    "/{workspace_id}/invite",
    status_code=status.HTTP_201_CREATED,
    summary="Invite a user to a workspace",
)
async def invite_workspace_member(
    workspace_id: str,
    body: WorkspaceInviteRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)] = None,
    db: Annotated[DatabaseService, Depends(get_database)] = None,
):
    """Invite a user to the workspace (owner-only, Req 2.4, 2.5)."""
    workspace = db.get_workspace(workspace_id)
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        )

    caller_role = db.get_workspace_member_role(workspace_id, current_user.id)
    if caller_role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace owners can invite users",
        )

    target_user_id = body.user_id.strip() if body.user_id else None
    if not target_user_id and body.email:
        target_user_id = db.find_user_id_by_email(body.email)

    if not target_user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target user not found",
        )

    if db.is_workspace_member(workspace_id, target_user_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this workspace",
        )

    member = db.add_workspace_member(workspace_id, target_user_id, body.role)
    return {"member": member}
