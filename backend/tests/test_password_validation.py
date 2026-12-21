"""
Property-based tests for password validation logic.

**Validates: Requirements 1.5**

Requirement 1.5: The Auth_Module SHALL enforce password requirements of minimum
8 characters with at least one uppercase, one lowercase, and one number.
"""

import re
import string

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st
from pydantic import ValidationError

from app.schemas.auth import SignupRequest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_signup(password: str) -> SignupRequest:
    """Attempt to construct a SignupRequest with the given password."""
    return SignupRequest(email="test@example.com", password=password, name="Test User")


def _meets_requirements(password: str) -> bool:
    """Mirror of the validator logic — used to generate valid/invalid inputs."""
    return (
        len(password) >= 8
        and bool(re.search(r"[A-Z]", password))
        and bool(re.search(r"[a-z]", password))
        and bool(re.search(r"\d", password))
    )


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Alphabet of safe printable ASCII that won't confuse Pydantic/email parsers
_safe_chars = string.ascii_letters + string.digits + "!@#$%^&*()-_=+[]{}|;:',.<>?"

# Strategy: generate a password that satisfies all four requirements
_valid_password = st.builds(
    lambda upper, lower, digit, extra: upper + lower + digit + extra,
    upper=st.text(string.ascii_uppercase, min_size=1, max_size=4),
    lower=st.text(string.ascii_lowercase, min_size=1, max_size=4),
    digit=st.text(string.digits, min_size=1, max_size=4),
    extra=st.text(_safe_chars, min_size=0, max_size=20),
).filter(_meets_requirements)  # guard: must pass all checks after concatenation


# ---------------------------------------------------------------------------
# Property 1a — Valid passwords are accepted
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(password=_valid_password)
def test_valid_password_is_accepted(password: str):
    """
    Property 1a: For every string that meets all four requirements
    (≥8 chars, ≥1 uppercase, ≥1 lowercase, ≥1 digit), the validator
    MUST accept it without raising a ValidationError.

    **Validates: Requirements 1.5**
    """
    # Should not raise
    model = _build_signup(password)
    assert model.password == password


# ---------------------------------------------------------------------------
# Property 1b — Passwords shorter than 8 characters are rejected
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(
    password=st.builds(
        lambda upper, lower, digit, extra: upper + lower + digit + extra,
        upper=st.text(string.ascii_uppercase, min_size=1, max_size=1),
        lower=st.text(string.ascii_lowercase, min_size=1, max_size=1),
        digit=st.text(string.digits, min_size=1, max_size=1),
        extra=st.text(_safe_chars, min_size=0, max_size=4),
    ).filter(lambda p: len(p) < 8)
)
def test_too_short_password_is_rejected(password: str):
    """
    Property 1b (length): Any password shorter than 8 characters MUST be
    rejected, even if it contains uppercase, lowercase, and a digit.

    **Validates: Requirements 1.5**
    """
    with pytest.raises(ValidationError) as exc_info:
        _build_signup(password)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "8 characters" in messages or "password" in messages


# ---------------------------------------------------------------------------
# Property 1c — Passwords missing an uppercase letter are rejected
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(
    password=st.text(
        string.ascii_lowercase + string.digits + "!@#$%",
        min_size=8,
        max_size=30,
    ).filter(lambda p: bool(re.search(r"\d", p)) and bool(re.search(r"[a-z]", p)))
)
def test_no_uppercase_password_is_rejected(password: str):
    """
    Property 1c (uppercase): Any password of valid length that contains no
    uppercase letter MUST be rejected.

    **Validates: Requirements 1.5**
    """
    assume(not re.search(r"[A-Z]", password))
    with pytest.raises(ValidationError) as exc_info:
        _build_signup(password)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "uppercase" in messages or "password" in messages


# ---------------------------------------------------------------------------
# Property 1d — Passwords missing a lowercase letter are rejected
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(
    password=st.text(
        string.ascii_uppercase + string.digits + "!@#$%",
        min_size=8,
        max_size=30,
    ).filter(lambda p: bool(re.search(r"\d", p)) and bool(re.search(r"[A-Z]", p)))
)
def test_no_lowercase_password_is_rejected(password: str):
    """
    Property 1d (lowercase): Any password of valid length that contains no
    lowercase letter MUST be rejected.

    **Validates: Requirements 1.5**
    """
    assume(not re.search(r"[a-z]", password))
    with pytest.raises(ValidationError) as exc_info:
        _build_signup(password)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "lowercase" in messages or "password" in messages


# ---------------------------------------------------------------------------
# Property 1e — Passwords missing a digit are rejected
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(
    password=st.text(
        string.ascii_letters + "!@#$%^&*",
        min_size=8,
        max_size=30,
    ).filter(
        lambda p: bool(re.search(r"[A-Z]", p)) and bool(re.search(r"[a-z]", p))
    )
)
def test_no_digit_password_is_rejected(password: str):
    """
    Property 1e (digit): Any password of valid length with uppercase and
    lowercase but no digit MUST be rejected.

    **Validates: Requirements 1.5**
    """
    assume(not re.search(r"\d", password))
    with pytest.raises(ValidationError) as exc_info:
        _build_signup(password)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "digit" in messages or "number" in messages or "password" in messages
