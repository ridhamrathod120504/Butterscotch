"""
Property-based tests for business onboarding form validation.

**Validates: Requirements 3.3, 3.4, 3.5**

Requirement 3.3: The Onboarding_Form SHALL validate business name length between
2 and 100 characters.

Requirement 3.4: The Onboarding_Form SHALL validate target customer description
and offerings description length between 50 and 500 characters.

Requirement 3.5: The Onboarding_Form SHALL validate website URL format when
provided.
"""

import string

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st
from pydantic import ValidationError

from app.schemas.business import BusinessCreate


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_VALID_TARGET = "A" * 50   # minimal valid description
_VALID_OFFERINGS = "B" * 50

_PRINTABLE = string.printable.replace("\n", "").replace("\r", "").replace("\t", "")

_SENTINEL = object()  # distinct from None so callers can pass None explicitly


def _build_business(
    company_name: str = "Acme Corp",
    target_customer=_SENTINEL,
    offerings=_SENTINEL,
    website_url=_SENTINEL,
) -> BusinessCreate:
    """Construct a BusinessCreate, filling required fields with safe defaults."""
    return BusinessCreate(
        workspace_id="ws-test",
        company_name=company_name,
        industry="Technology",
        target_customer=("X" * 50) if target_customer is _SENTINEL else target_customer,
        offerings=("Y" * 50) if offerings is _SENTINEL else offerings,
        website_url=None if website_url is _SENTINEL else website_url,
    )


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Property 2 — business name strings
_valid_name = st.text(
    alphabet=string.ascii_letters + string.digits + " .-_",
    min_size=2,
    max_size=100,
).filter(lambda s: 2 <= len(s) <= 100)

_too_short_name = st.text(
    alphabet=string.ascii_letters + string.digits,
    min_size=0,
    max_size=1,
).filter(lambda s: len(s) < 2)

_too_long_name = st.text(
    alphabet=string.ascii_letters + string.digits + " ",
    min_size=101,
    max_size=200,
)

# Property 3 — description strings
_valid_description = st.text(
    alphabet=_PRINTABLE,
    min_size=50,
    max_size=500,
).filter(lambda s: 50 <= len(s) <= 500)

_too_short_description = st.text(
    alphabet=string.ascii_letters + string.digits + " ",
    min_size=0,
    max_size=49,
).filter(lambda s: len(s) < 50)

_too_long_description = st.text(
    alphabet=string.ascii_letters + string.digits + " ",
    min_size=501,
    max_size=600,
)

# Property 4 — URL strategies
_valid_url = st.one_of(
    st.builds(
        lambda host, path: f"https://{host}.com{path}",
        host=st.text(string.ascii_lowercase, min_size=3, max_size=20),
        path=st.one_of(st.just(""), st.just("/"), st.just("/about")),
    ),
    st.builds(
        lambda host: f"http://{host}.org",
        host=st.text(string.ascii_lowercase, min_size=3, max_size=20),
    ),
).filter(lambda u: u.startswith("http"))

_invalid_url = st.one_of(
    # Missing scheme entirely
    st.text(string.ascii_lowercase, min_size=4, max_size=30).map(
        lambda s: f"{s}.com"
    ),
    # Wrong scheme
    st.just("ftp://example.com"),
    st.just("file:///home/user/file"),
    # Plain words
    st.text(
        string.ascii_lowercase + " ",
        min_size=5,
        max_size=30,
    ).filter(lambda s: not s.startswith("http")),
)


# ===========================================================================
# Property 2 — Business Name Length Validation
# ===========================================================================


@settings(max_examples=100)
@given(name=_valid_name)
def test_valid_name_is_accepted(name: str):
    """
    Property 2a: Any business name with 2–100 characters MUST be accepted.

    **Validates: Requirements 3.3**
    """
    model = _build_business(company_name=name)
    assert model.company_name == name


@settings(max_examples=100)
@given(name=_too_short_name)
def test_name_too_short_is_rejected(name: str):
    """
    Property 2b (min length): Any business name shorter than 2 characters
    MUST be rejected.

    **Validates: Requirements 3.3**
    """
    assume(len(name) < 2)
    with pytest.raises(ValidationError) as exc_info:
        _build_business(company_name=name)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "2" in messages or "business name" in messages or "least" in messages


@settings(max_examples=100)
@given(name=_too_long_name)
def test_name_too_long_is_rejected(name: str):
    """
    Property 2c (max length): Any business name longer than 100 characters
    MUST be rejected.

    **Validates: Requirements 3.3**
    """
    assume(len(name) > 100)
    with pytest.raises(ValidationError) as exc_info:
        _build_business(company_name=name)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "100" in messages or "business name" in messages or "most" in messages


# ===========================================================================
# Property 3 — Description Length Validation (target_customer & offerings)
# ===========================================================================


@settings(max_examples=100)
@given(description=_valid_description)
def test_valid_target_customer_is_accepted(description: str):
    """
    Property 3a: Any target_customer description with 50–500 characters MUST
    be accepted.

    **Validates: Requirements 3.4**
    """
    model = _build_business(target_customer=description)
    assert model.target_customer == description


@settings(max_examples=100)
@given(description=_valid_description)
def test_valid_offerings_is_accepted(description: str):
    """
    Property 3b: Any offerings description with 50–500 characters MUST be
    accepted.

    **Validates: Requirements 3.4**
    """
    model = _build_business(offerings=description)
    assert model.offerings == description


@settings(max_examples=100)
@given(description=_too_short_description)
def test_target_customer_too_short_is_rejected(description: str):
    """
    Property 3c (min length): Any target_customer description shorter than
    50 characters MUST be rejected.

    **Validates: Requirements 3.4**
    """
    assume(len(description) < 50)
    with pytest.raises(ValidationError) as exc_info:
        _build_business(target_customer=description)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "50" in messages or "target customer" in messages or "least" in messages


@settings(max_examples=100)
@given(description=_too_short_description)
def test_offerings_too_short_is_rejected(description: str):
    """
    Property 3d (min length): Any offerings description shorter than 50
    characters MUST be rejected.

    **Validates: Requirements 3.4**
    """
    assume(len(description) < 50)
    with pytest.raises(ValidationError) as exc_info:
        _build_business(offerings=description)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "50" in messages or "offerings" in messages or "least" in messages


@settings(max_examples=100)
@given(description=_too_long_description)
def test_target_customer_too_long_is_rejected(description: str):
    """
    Property 3e (max length): Any target_customer description longer than 500
    characters MUST be rejected.

    **Validates: Requirements 3.4**
    """
    assume(len(description) > 500)
    with pytest.raises(ValidationError) as exc_info:
        _build_business(target_customer=description)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "500" in messages or "target customer" in messages or "most" in messages


@settings(max_examples=100)
@given(description=_too_long_description)
def test_offerings_too_long_is_rejected(description: str):
    """
    Property 3f (max length): Any offerings description longer than 500
    characters MUST be rejected.

    **Validates: Requirements 3.4**
    """
    assume(len(description) > 500)
    with pytest.raises(ValidationError) as exc_info:
        _build_business(offerings=description)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "500" in messages or "offerings" in messages or "most" in messages


# ===========================================================================
# Property 4 — URL Format Validation
# ===========================================================================


@settings(max_examples=100)
@given(url=_valid_url)
def test_valid_url_is_accepted(url: str):
    """
    Property 4a: Any well-formed URL starting with http:// or https:// MUST
    be accepted when provided.

    **Validates: Requirements 3.5**
    """
    model = _build_business(website_url=url)
    assert model.website_url == url


def test_none_url_is_accepted():
    """
    Property 4b (optional): When website_url is not provided (None), the
    schema MUST accept the business without error.

    **Validates: Requirements 3.5**
    """
    model = _build_business(website_url=None)
    assert model.website_url is None


@settings(max_examples=100)
@given(url=_invalid_url)
def test_invalid_url_is_rejected(url: str):
    """
    Property 4c (rejection): Any string that is not a valid http/https URL
    MUST be rejected when supplied as website_url.

    **Validates: Requirements 3.5**
    """
    assume(not url.lower().startswith("http://") and not url.lower().startswith("https://"))
    with pytest.raises(ValidationError) as exc_info:
        _build_business(website_url=url)
    errors = exc_info.value.errors()
    messages = " ".join(e["msg"] for e in errors).lower()
    assert "url" in messages or "website" in messages or "http" in messages
