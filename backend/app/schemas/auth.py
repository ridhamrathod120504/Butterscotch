"""Pydantic schemas for authentication endpoints"""

import re
from typing import Optional
from pydantic import BaseModel, EmailStr, field_validator


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class SignupRequest(BaseModel):
    """Body for POST /api/v1/auth/signup"""

    email: EmailStr
    password: str
    name: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        """Enforce password requirements (Req 1.5):
        - Minimum 8 characters
        - At least one uppercase letter
        - At least one lowercase letter
        - At least one digit
        """
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"\d", value):
            raise ValueError("Password must contain at least one digit")
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 1:
            raise ValueError("Name cannot be empty")
        return value


class LoginRequest(BaseModel):
    """Body for POST /api/v1/auth/login"""

    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    """Body for POST /api/v1/auth/forgot-password"""

    email: EmailStr


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class UserResponse(BaseModel):
    """Public user object returned in token responses"""

    id: str
    email: str
    name: Optional[str] = None


class TokenResponse(BaseModel):
    """Token + user payload returned on signup / login / refresh"""

    token: str
    token_type: str = "bearer"
    expires_in: int  # seconds until expiry
    user: UserResponse


class SuccessResponse(BaseModel):
    """Generic success/failure envelope"""

    success: bool
    message: Optional[str] = None
