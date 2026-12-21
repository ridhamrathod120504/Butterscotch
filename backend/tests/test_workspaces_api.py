"""Unit tests for workspace management API endpoints (Req 2.1–2.7)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.api.v1.workspaces import (
    create_workspace,
    get_workspace_detail,
    invite_workspace_member,
    list_workspaces,
)
from app.schemas.auth import UserResponse
from app.schemas.workspace import WorkspaceCreateRequest, WorkspaceInviteRequest


def _run_sync_coro(coro):
    """Drive a non-blocking coroutine without creating a Windows ProactorEventLoop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def _mock_user(user_id: str = "user-1") -> UserResponse:
    return UserResponse(id=user_id, email="owner@example.com")


class TestWorkspacesApi:
    def test_list_workspaces_creates_default_when_empty(self):
        mock_db = MagicMock()
        mock_db.get_user_workspaces.return_value = []
        mock_db.create_workspace.return_value = {
            "id": "ws-default",
            "name": "My Workspace",
            "owner_id": "user-1",
        }
        mock_db.is_workspace_member.return_value = True

        body = _run_sync_coro(
            list_workspaces(current_user=_mock_user(), db=mock_db)
        )

        mock_db.create_workspace.assert_called_once_with("My Workspace", "user-1")
        assert len(body["workspaces"]) == 1
        assert body["workspaces"][0]["id"] == "ws-default"
        assert body["workspaces"][0]["role"] == "owner"

    def test_create_workspace_enforces_unique_name(self):
        mock_db = MagicMock()
        mock_db.get_user_workspaces.return_value = [
            {
                "workspace_id": "ws-1",
                "role": "owner",
                "workspaces": {"id": "ws-1", "name": "Acme Agency", "owner_id": "user-1"},
            }
        ]

        with pytest.raises(HTTPException) as exc_info:
            _run_sync_coro(
                create_workspace(
                    body=WorkspaceCreateRequest(name="acme agency"),
                    current_user=_mock_user(),
                    db=mock_db,
                )
            )
        assert exc_info.value.status_code == 409

        mock_db.create_workspace.return_value = {
            "id": "ws-2",
            "name": "Client Beta",
            "owner_id": "user-1",
        }
        mock_db.is_workspace_member.return_value = True
        created = _run_sync_coro(
            create_workspace(
                body=WorkspaceCreateRequest(name="Client Beta"),
                current_user=_mock_user(),
                db=mock_db,
            )
        )
        assert created["workspace"]["id"] == "ws-2"

    def test_get_workspace_detail_requires_membership(self):
        mock_db = MagicMock()
        mock_db.get_workspace.return_value = {"id": "ws-1", "name": "Acme"}
        mock_db.get_workspace_member_role.return_value = None

        with pytest.raises(HTTPException) as exc_info:
            _run_sync_coro(
                get_workspace_detail(
                    workspace_id="ws-1", current_user=_mock_user(), db=mock_db
                )
            )
        assert exc_info.value.status_code == 403

        mock_db.get_workspace_member_role.return_value = "viewer"
        mock_db.get_workspace_members.return_value = [
            {"user_id": "user-1", "role": "viewer"}
        ]
        detail = _run_sync_coro(
            get_workspace_detail(
                workspace_id="ws-1", current_user=_mock_user(), db=mock_db
            )
        )
        assert detail["role"] == "viewer"
        assert len(detail["members"]) == 1

    def test_invite_workspace_member_requires_owner_role(self):
        mock_db = MagicMock()
        mock_db.get_workspace.return_value = {"id": "ws-1", "name": "Acme"}
        mock_db.get_workspace_member_role.return_value = "admin"

        with pytest.raises(HTTPException) as exc_info:
            _run_sync_coro(
                invite_workspace_member(
                    workspace_id="ws-1",
                    body=WorkspaceInviteRequest(user_id="user-2", role="member"),
                    current_user=_mock_user(),
                    db=mock_db,
                )
            )
        assert exc_info.value.status_code == 403

        mock_db.get_workspace_member_role.return_value = "owner"
        mock_db.is_workspace_member.return_value = False
        mock_db.add_workspace_member.return_value = {
            "workspace_id": "ws-1",
            "user_id": "user-2",
            "role": "member",
        }
        res = _run_sync_coro(
            invite_workspace_member(
                workspace_id="ws-1",
                body=WorkspaceInviteRequest(user_id="user-2", role="member"),
                current_user=_mock_user(),
                db=mock_db,
            )
        )
        assert res["member"]["role"] == "member"
