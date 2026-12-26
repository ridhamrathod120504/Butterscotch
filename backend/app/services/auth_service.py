"""Authentication service: JWT generation/validation and Supabase Auth integration"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import settings
from app.db.supabase import get_supabase_client
from app.schemas.auth import UserResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Password hashing (bcrypt, Req 1.6)
# ---------------------------------------------------------------------------

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    """Return bcrypt hash of *plain* password."""
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Return True when *plain* matches *hashed*."""
    return _pwd_context.verify(plain, hashed)


# ---------------------------------------------------------------------------
# JWT helpers (Req 1.2, 1.3)
# ---------------------------------------------------------------------------

def create_access_token(
    user_id: str,
    email: str,
    name: Optional[str] = None,
    expires_delta: Optional[timedelta] = None,
) -> tuple[str, int]:
    """Create a signed JWT access token.

    Returns:
        (encoded_token, expires_in_seconds)
    """
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.JWT_EXPIRATION_MINUTES)

    expire = datetime.now(timezone.utc) + expires_delta
    expires_in = int(expires_delta.total_seconds())

    payload = {
        "sub": user_id,
        "email": email,
        "name": name,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token, expires_in


def decode_access_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT token.

    Returns the decoded payload dict, or None when the token is invalid/expired.
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        # Require a subject claim
        if payload.get("sub") is None:
            return None
        return payload
    except JWTError as exc:
        logger.debug("JWT decode failed: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Supabase Auth operations
# ---------------------------------------------------------------------------

class AuthService:
    """Wraps Supabase Auth calls and issues application-level JWTs."""

    def __init__(self):
        self.supabase = get_supabase_client()

    # ------------------------------------------------------------------
    # Sign-up
    # ------------------------------------------------------------------

    def sign_up(
        self, email: str, password: str, name: str
    ) -> tuple[str, int, UserResponse]:
        """Create a new Supabase Auth user and issue a JWT.

        Returns:
            (token, expires_in, user)

        Raises:
            ValueError: When the email is already registered or Supabase
                        returns a business-logic error.
            RuntimeError: On unexpected Supabase errors.
        """
        try:
            response = self.supabase.auth.sign_up(
                {
                    "email": email,
                    "password": password,
                    "options": {"data": {"name": name}},
                }
            )
        except Exception as exc:
            msg = str(exc)
            logger.error("Supabase sign_up error: %s", msg)
            lowered = msg.lower()
            if any(k in lowered for k in ("invalid", "already", "registered", "password", "rate")):
                raise ValueError(msg) from exc
            raise RuntimeError("Authentication service error") from exc

        if response.user is None:
            # Supabase returns a user=None when the email is already taken
            # (without raising an exception in some SDK versions).
            raise ValueError("An account with this email already exists")

        supabase_user = response.user
        user = UserResponse(
            id=supabase_user.id,
            email=supabase_user.email,
            name=supabase_user.user_metadata.get("name") if supabase_user.user_metadata else name,
        )

        token, expires_in = create_access_token(
            user_id=user.id,
            email=user.email,
            name=user.name,
        )
        return token, expires_in, user

    # ------------------------------------------------------------------
    # Login
    # ------------------------------------------------------------------

    def login(
        self, email: str, password: str
    ) -> tuple[str, int, UserResponse]:
        """Authenticate with Supabase and issue a JWT.

        Returns:
            (token, expires_in, user)

        Raises:
            ValueError: On invalid credentials.
            RuntimeError: On unexpected Supabase errors.
        """
        try:
            response = self.supabase.auth.sign_in_with_password(
                {"email": email, "password": password}
            )
        except Exception as exc:
            # Supabase raises an AuthApiError for wrong credentials
            error_msg = str(exc).lower()
            if "invalid" in error_msg or "credentials" in error_msg or "email" in error_msg:
                raise ValueError("Invalid email or password") from exc
            logger.error("Supabase sign_in error: %s", exc)
            raise RuntimeError("Authentication service error") from exc

        if response.user is None:
            raise ValueError("Invalid email or password")

        supabase_user = response.user
        user = UserResponse(
            id=supabase_user.id,
            email=supabase_user.email,
            name=supabase_user.user_metadata.get("name") if supabase_user.user_metadata else None,
        )

        token, expires_in = create_access_token(
            user_id=user.id,
            email=user.email,
            name=user.name,
        )
        return token, expires_in, user

    # ------------------------------------------------------------------
    # Logout
    # ------------------------------------------------------------------

    def logout(self, token: str) -> None:
        """Sign the user out of Supabase (invalidates server-side session).

        We call sign_out on the Supabase session so server-side tokens are
        cleared.  Our application JWTs are stateless; the client should
        discard them after this call.

        Raises:
            RuntimeError: On unexpected Supabase errors.
        """
        try:
            self.supabase.auth.sign_out()
        except Exception as exc:
            logger.warning("Supabase sign_out error (non-critical): %s", exc)
            # We log but don't re-raise: the client should discard its JWT
            # regardless of whether the Supabase session was cleared.

    # ------------------------------------------------------------------
    # Token refresh
    # ------------------------------------------------------------------

    def refresh_token(
        self, payload: dict
    ) -> tuple[str, int, UserResponse]:
        """Issue a new JWT from a valid (possibly expired-window) payload.

        We re-issue a fresh token from the validated JWT payload without
        calling Supabase, keeping the user experience smooth.

        Returns:
            (new_token, expires_in, user)
        """
        user = UserResponse(
            id=payload["sub"],
            email=payload["email"],
            name=payload.get("name"),
        )
        token, expires_in = create_access_token(
            user_id=user.id,
            email=user.email,
            name=user.name,
        )
        return token, expires_in, user

    # ------------------------------------------------------------------
    # Forgot password
    # ------------------------------------------------------------------

    def send_password_reset(self, email: str) -> None:
        """Send a password reset email via Supabase Auth (Req 1.4).

        Does not reveal whether the email is registered (security best
        practice).

        Raises:
            RuntimeError: On unexpected Supabase errors.
        """
        try:
            self.supabase.auth.reset_password_email(email)
        except Exception as exc:
            logger.error("Supabase reset_password error: %s", exc)
            raise RuntimeError("Authentication service error") from exc

    # ------------------------------------------------------------------
    # Token verification helper used by the dependency
    # ------------------------------------------------------------------

    @staticmethod
    def verify_token(token: str) -> Optional[dict]:
        """Wrapper around decode_access_token for use in dependencies."""
        return decode_access_token(token)
