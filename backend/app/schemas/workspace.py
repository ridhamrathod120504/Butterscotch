"""Pydantic schemas for workspace management endpoints.

Requirements covered: 2.1–2.7
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

WorkspaceRole = Literal["owner", "admin", "member", "viewer"]


class WorkspaceCreateRequest(BaseModel):
    """Request body for POST /api/v1/workspaces (Req 2.2)."""

    name: str = Field(..., min_length=2, max_length=100)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("Workspace name must be at least 2 characters")
        return stripped


class WorkspaceInviteRequest(BaseModel):
    """Request body for POST /api/v1/workspaces/{id}/invite (Req 2.4, 2.5)."""

    user_id: Optional[str] = Field(None, min_length=1, max_length=128)
    email: Optional[str] = Field(None, min_length=3, max_length=255)
    role: WorkspaceRole = "member"

    @model_validator(mode="after")
    def validate_target(self) -> "WorkspaceInviteRequest":
        if not (self.user_id and self.user_id.strip()) and not (
            self.email and self.email.strip()
        ):
            raise ValueError("Either user_id or email is required")
        return self
