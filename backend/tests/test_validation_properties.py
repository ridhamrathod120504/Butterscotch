"""Property-based tests for email and phone validation logic.

Validates: Requirements 16.1, 16.3

Property 8: Email Format Validation
Property 9: Indian Phone Number Validation
"""

from __future__ import annotations

import string

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from app.services.validation_service import (
    validate_email_address,
    validate_indian_phone,
)

# ---------------------------------------------------------------------------
# Shared strategies
# ---------------------------------------------------------------------------

# Realistic TLDs (2-6 chars) accepted by email_validator
_TLDS = ["com", "org", "net", "io", "co.in", "in", "biz", "info", "edu", "gov"]

_LABEL_CHARS = string.ascii_lowercase + string.digits

# Strategy for a valid domain label (1-15 alphanumeric chars)
_domain_label_st = st.text(alphabet=_LABEL_CHARS, min_size=2, max_size=15).filter(
    lambda s: s[0].isalpha()
)

# Strategy for a valid local part (letters/digits/dots/plusses/underscores)
_local_part_st = st.text(
    alphabet=string.ascii_lowercase + string.digits + "._+-",
    min_size=1,
    max_size=20,
).filter(lambda s: s[0] not in ".+-" and s[-1] not in ".+-" and ".." not in s)

# Full well-formed email strategy
_valid_email_st = st.builds(
    lambda local, domain, tld: f"{local}@{domain}.{tld}",
    local=_local_part_st,
    domain=_domain_label_st,
    tld=st.sampled_from(_TLDS),
)


# ---------------------------------------------------------------------------
# Property 8: Email Format Validation
# Validates: Requirements 16.1
# ---------------------------------------------------------------------------


class TestEmailFormatValidationProperties:
    """Property 8: Email Format Validation — Validates: Requirements 16.1"""

    @settings(max_examples=100, deadline=None)
    @given(_valid_email_st)
    def test_valid_emails_pass_format_check(self, email: str):
        """**Validates: Requirements 16.1**

        Property: for any syntactically valid email address (proper local part,
        domain label, and known TLD), format_valid must be True.

        deadline=None: validate_email_address may invoke email_validator's
        format check which can take variable time; we care about correctness,
        not timing.
        """
        result = validate_email_address(email)
        assert result["format_valid"] is True, (
            f"Well-formed email {email!r} failed format check; result: {result}"
        )

    @settings(max_examples=100)
    @given(
        st.text(
            alphabet=string.ascii_letters + string.digits + "_.-",
            min_size=1,
            max_size=50,
        )
    )
    def test_strings_without_at_always_fail(self, text: str):
        """**Validates: Requirements 16.1**

        Property: any string containing no '@' character must fail
        format validation.
        """
        assume("@" not in text)
        result = validate_email_address(text)
        assert result["format_valid"] is False, (
            f"String without '@' ({text!r}) incorrectly passed format check; result: {result}"
        )
        assert result["valid"] is False, (
            f"String without '@' ({text!r}) incorrectly marked valid; result: {result}"
        )

    @settings(max_examples=100)
    @given(st.just(""))
    def test_empty_string_fails_format_check(self, email: str):
        """**Validates: Requirements 16.1**

        Property: empty string must always fail format validation.
        """
        result = validate_email_address(email)
        assert result["format_valid"] is False
        assert result["valid"] is False

    @settings(max_examples=100)
    @given(
        st.builds(
            lambda local, domain: f"{local}@{domain}",
            local=_local_part_st,
            domain=_domain_label_st,  # no dot → no TLD
        )
    )
    def test_local_at_no_tld_fails(self, email: str):
        """**Validates: Requirements 16.1**

        Property: 'local@domain' without a TLD (no dot after @) must fail
        format validation — the domain must contain at least one dot.
        """
        _, domain_part = email.split("@", 1)
        assume("." not in domain_part)
        result = validate_email_address(email)
        assert result["format_valid"] is False, (
            f"Email without TLD ({email!r}) incorrectly passed format check; result: {result}"
        )


# ---------------------------------------------------------------------------
# Property 9: Indian Phone Number Validation
# Validates: Requirements 16.3
# ---------------------------------------------------------------------------


class TestIndianPhoneValidationProperties:
    """Property 9: Indian Phone Number Validation — Validates: Requirements 16.3"""

    @settings(max_examples=100)
    @given(st.from_regex(r"[6-9]\d{9}", fullmatch=True))
    def test_valid_10_digit_indian_numbers_always_pass(self, phone: str):
        """**Validates: Requirements 16.3**

        Property: any 10-digit number starting with 6, 7, 8, or 9
        must always be valid.
        """
        result = validate_indian_phone(phone)
        assert result["valid"] is True, (
            f"Valid Indian number {phone!r} failed validation; result: {result}"
        )
        assert result["formatted"] == phone, (
            f"Formatted output {result['formatted']!r} does not match input {phone!r}"
        )
        assert result["type"] == "mobile"

    @settings(max_examples=100)
    @given(st.from_regex(r"[0-5]\d{9}", fullmatch=True))
    def test_numbers_with_wrong_leading_digit_always_fail(self, phone: str):
        """**Validates: Requirements 16.3**

        Property: any 10-digit number starting with 0–5 must always fail
        Indian mobile validation.
        """
        result = validate_indian_phone(phone)
        assert result["valid"] is False, (
            f"Number with invalid leading digit {phone!r} incorrectly passed; result: {result}"
        )

    @settings(max_examples=100)
    @given(st.from_regex(r"\d{1,9}", fullmatch=True))
    def test_fewer_than_10_digits_always_fail(self, phone: str):
        """**Validates: Requirements 16.3**

        Property: numeric strings with fewer than 10 digits must always fail
        validation (too short to be a valid Indian mobile number).
        """
        assume(len(phone) < 10)
        result = validate_indian_phone(phone)
        assert result["valid"] is False, (
            f"Short number {phone!r} (len={len(phone)}) incorrectly passed; result: {result}"
        )

    @settings(max_examples=100)
    @given(st.from_regex(r"[6-9]\d{9}", fullmatch=True))
    def test_valid_number_with_country_code_prefix_passes(self, digits: str):
        """**Validates: Requirements 16.3**

        Property: a valid 10-digit number prefixed with '91' (12 digits total)
        must still be accepted — the country code is stripped before validation.
        """
        phone_with_cc = "91" + digits
        result = validate_indian_phone(phone_with_cc)
        assert result["valid"] is True, (
            f"Number with country code {phone_with_cc!r} failed; result: {result}"
        )
        assert result["formatted"] == digits

    @settings(max_examples=100)
    @given(st.from_regex(r"[0-5]\d{10}", fullmatch=True))
    def test_11_digit_numbers_starting_with_0_to_5_fail(self, phone: str):
        """**Validates: Requirements 16.3**

        Property: 11-digit numbers starting with 0–5 must fail
        (not a valid country-code prefix scenario).
        """
        assume(len(phone) == 11)
        result = validate_indian_phone(phone)
        assert result["valid"] is False, (
            f"11-digit number {phone!r} incorrectly passed; result: {result}"
        )
