"""Tests for app.services.validation_service.

Covers Requirements: 16.1, 16.2, 16.3, 16.4, 16.5, 16.6, 16.7, 16.8, 16.9
"""

from __future__ import annotations

import pytest

from app.services.validation_service import (
    LeadValidation,
    calculate_data_completeness,
    validate_email_address,
    validate_indian_phone,
    validate_lead,
    validate_website,
)


# ---------------------------------------------------------------------------
# Email validation (Req 16.1, 16.2, 16.7)
# ---------------------------------------------------------------------------


class TestValidateEmailAddress:
    def test_valid_format_flag_set(self):
        """Req 16.1 – well-formed emails pass format check."""
        result = validate_email_address("alice@companydomain.org")
        assert result["format_valid"] is True

    def test_invalid_format_no_at_symbol(self):
        """Req 16.1 – string without @ fails format check."""
        result = validate_email_address("notanemail")
        assert result["format_valid"] is False
        assert result["valid"] is False

    def test_invalid_format_missing_tld(self):
        """Req 16.1 – email without TLD fails format check."""
        result = validate_email_address("user@nodomain")
        assert result["format_valid"] is False

    def test_disposable_domain_blocked(self):
        """Req 16.2 – known disposable domain sets disposable flag and valid=False."""
        result = validate_email_address("temp@mailinator.com")
        assert result["disposable"] is True
        assert result["valid"] is False

    def test_another_disposable_domain(self):
        """Req 16.2 – yopmail.com is in the blocklist."""
        result = validate_email_address("user@yopmail.com")
        assert result["disposable"] is True
        assert result["valid"] is False

    def test_indian_disposable_domain(self):
        """Req 16.2 – Indian-specific disposable domain blocked."""
        result = validate_email_address("user@tempmail.in")
        assert result["disposable"] is True
        assert result["valid"] is False

    def test_none_input_returns_invalid(self):
        """Req 16.7 – None input returns all-False dict without raising."""
        result = validate_email_address(None)
        assert result["valid"] is False
        assert result["format_valid"] is False

    def test_empty_string_returns_invalid(self):
        """Req 16.7 – empty string returns invalid without raising."""
        result = validate_email_address("")
        assert result["valid"] is False

    def test_public_domain_not_flagged_as_business(self):
        """Gmail is not a business domain."""
        result = validate_email_address("user@gmail.com")
        assert result["business_domain"] is False

    def test_non_public_domain_flagged_as_business(self):
        """Custom domain is treated as a business domain."""
        result = validate_email_address("ceo@mybrand.com")
        assert result["business_domain"] is True

    def test_result_has_all_required_keys(self):
        """Return dict always contains the five documented keys."""
        result = validate_email_address("someone@example.net")
        assert set(result.keys()) >= {"valid", "format_valid", "domain_valid", "disposable", "business_domain"}


# ---------------------------------------------------------------------------
# Phone validation (Req 16.3, 16.8)
# ---------------------------------------------------------------------------


class TestValidateIndianPhone:
    @pytest.mark.parametrize(
        "phone",
        [
            "9876543210",
            "8123456789",
            "7000000001",
            "6999999999",
        ],
    )
    def test_valid_10_digit_mobiles(self, phone: str):
        """Req 16.3 – 10-digit numbers starting with 6–9 are valid."""
        result = validate_indian_phone(phone)
        assert result["valid"] is True
        assert result["formatted"] == phone
        assert result["type"] == "mobile"

    def test_plus91_prefix_stripped(self):
        """Req 16.3 – +91 country code is removed before validation."""
        result = validate_indian_phone("+919876543210")
        assert result["valid"] is True
        assert result["formatted"] == "9876543210"

    def test_91_prefix_12_digits_stripped(self):
        """Req 16.3 – 91-prefixed 12-digit number is stripped correctly."""
        result = validate_indian_phone("919876543210")
        assert result["valid"] is True
        assert result["formatted"] == "9876543210"

    def test_non_digit_chars_stripped(self):
        """Req 16.3 – dashes, spaces, parentheses ignored."""
        result = validate_indian_phone("98 765-43210")
        assert result["valid"] is True
        assert result["formatted"] == "9876543210"

    def test_starts_with_5_invalid(self):
        """Req 16.3 – numbers starting with 5 are not valid Indian mobile."""
        result = validate_indian_phone("5876543210")
        assert result["valid"] is False

    def test_starts_with_0_invalid(self):
        """Req 16.3 – landline-style 0-prefix not valid mobile."""
        result = validate_indian_phone("0876543210")
        assert result["valid"] is False

    def test_too_short_invalid(self):
        """Req 16.3 – 9-digit numbers are invalid."""
        result = validate_indian_phone("987654321")
        assert result["valid"] is False

    def test_too_long_invalid(self):
        """Req 16.3 – 11-digit numbers (no country code) are invalid."""
        result = validate_indian_phone("98765432109")
        assert result["valid"] is False

    def test_none_returns_invalid(self):
        """Req 16.8 – None input returns invalid without raising."""
        result = validate_indian_phone(None)
        assert result["valid"] is False
        assert result["formatted"] is None

    def test_empty_string_invalid(self):
        """Req 16.8 – empty string returns invalid."""
        result = validate_indian_phone("")
        assert result["valid"] is False

    def test_result_keys_present(self):
        result = validate_indian_phone("9876543210")
        assert set(result.keys()) >= {"valid", "formatted", "type"}


# ---------------------------------------------------------------------------
# Website validation (Req 16.4, 16.5, 16.6)
# ---------------------------------------------------------------------------


class TestValidateWebsite:
    def test_none_returns_inactive(self):
        """Req 16.4 – None returns inactive with error message."""
        result = validate_website(None)
        assert result["active"] is False
        assert result["error"] is not None

    def test_empty_string_returns_inactive(self):
        """Req 16.4 – empty string returns inactive."""
        result = validate_website("")
        assert result["active"] is False

    def test_invalid_url_format(self):
        """Req 16.4 – string that doesn't form a valid URL returns inactive."""
        result = validate_website("not a url at all!!")
        assert result["active"] is False
        assert result["error"] is not None

    def test_bare_domain_gets_https_prefix(self):
        """Bare domain without scheme is prefixed with https:// for the check."""
        # This may or may not succeed depending on network, but should not raise.
        result = validate_website("google.com")
        assert isinstance(result["active"], bool)

    def test_result_keys_present(self):
        result = validate_website("https://example.com")
        assert set(result.keys()) >= {"active", "status_code", "error"}

    def test_active_site_returns_true(self):
        """Req 16.5 – a reachable site with 2xx status is marked active."""
        # Use httpbin or a real stable URL; skip if network unavailable.
        try:
            result = validate_website("https://www.google.com")
        except Exception:
            pytest.skip("Network unavailable")
        # Google should reliably return 2xx
        assert result["active"] is True
        assert result["status_code"] is not None
        assert 200 <= result["status_code"] < 300

    def test_unreachable_url_returns_inactive(self):
        """Req 16.6 – an unreachable host returns active=False with error."""
        result = validate_website("https://this-domain-absolutely-does-not-exist-xyz.invalid")
        assert result["active"] is False
        assert result["error"] is not None


# ---------------------------------------------------------------------------
# Data completeness (Req 16.9)
# ---------------------------------------------------------------------------


class TestCalculateDataCompleteness:
    def test_all_fields_filled_returns_100(self):
        """Req 16.9 – 11/11 non-empty fields → 100%."""
        lead = {
            "company_name": "Acme",
            "contact_person_name": "Alice",
            "email": "alice@acme.com",
            "phone": "9876543210",
            "website": "https://acme.com",
            "linkedin_url": "https://linkedin.com/company/acme",
            "address": "1 Main St",
            "city": "Mumbai",
            "state": "Maharashtra",
            "industry": "Technology",
            "company_size": "11-50",
        }
        assert calculate_data_completeness(lead) == 100

    def test_no_fields_returns_0(self):
        """Req 16.9 – empty dict → 0%."""
        assert calculate_data_completeness({}) == 0

    def test_none_returns_0(self):
        """Req 16.9 – None input → 0%."""
        assert calculate_data_completeness(None) == 0

    def test_partial_fields_returns_correct_percentage(self):
        """Req 16.9 – fractional completeness rounded correctly."""
        lead = {
            "company_name": "Acme",
            "contact_person_name": "Bob",
            "email": "bob@acme.com",
            # 3 out of 11 fields
        }
        expected = round(3 / 11 * 100)
        assert calculate_data_completeness(lead) == expected

    def test_null_values_not_counted(self):
        """Req 16.9 – explicit None values are not counted as filled."""
        lead = {field: None for field in [
            "company_name", "contact_person_name", "email",
            "phone", "website", "linkedin_url",
            "address", "city", "state", "industry", "company_size",
        ]}
        assert calculate_data_completeness(lead) == 0

    def test_whitespace_values_not_counted(self):
        """Req 16.9 – whitespace-only strings are not counted as filled."""
        lead = {"company_name": "   ", "email": "alice@acme.com"}
        expected = round(1 / 11 * 100)
        assert calculate_data_completeness(lead) == expected

    def test_object_with_attributes(self):
        """Req 16.9 – works with attribute-based objects, not just dicts."""

        class FakeLead:
            company_name = "Acme"
            contact_person_name = "Eve"
            email = "eve@acme.com"
            phone = None
            website = None
            linkedin_url = None
            address = None
            city = None
            state = None
            industry = None
            company_size = None

        expected = round(3 / 11 * 100)
        assert calculate_data_completeness(FakeLead()) == expected


# ---------------------------------------------------------------------------
# validate_lead integration (Req 16.7, 16.8, 16.9)
# ---------------------------------------------------------------------------


class TestValidateLead:
    def test_returns_lead_validation_instance(self):
        result = validate_lead({})
        assert isinstance(result, LeadValidation)

    def test_none_input_returns_defaults(self):
        """None lead returns all-False flags and 0 completeness."""
        result = validate_lead(None)
        assert result.email_valid is False
        assert result.phone_valid is False
        assert result.website_active is False
        assert result.data_completeness == 0

    def test_valid_phone_flag_set(self):
        """Req 16.8 – valid phone number sets phone_valid=True."""
        result = validate_lead({"phone": "9876543210"})
        assert result.phone_valid is True

    def test_invalid_phone_flag_unset(self):
        """Req 16.8 – invalid phone leaves phone_valid=False."""
        result = validate_lead({"phone": "12345"})
        assert result.phone_valid is False

    def test_disposable_email_flag_unset(self):
        """Req 16.7 – disposable email sets email_valid=False."""
        result = validate_lead({"email": "someone@mailinator.com"})
        assert result.email_valid is False

    def test_data_completeness_in_result(self):
        """Req 16.9 – completeness propagated into result."""
        lead = {
            "company_name": "X",
            "contact_person_name": "Y",
            "email": "y@x.com",
            "phone": "9000000001",
            "website": "https://x.com",
            "linkedin_url": "https://linkedin.com/x",
            "address": "1 St",
            "city": "Delhi",
            "state": "Delhi",
            "industry": "Retail",
            "company_size": "1-10",
        }
        result = validate_lead(lead)
        assert result.data_completeness == 100

    def test_details_dicts_populated(self):
        """All three detail dicts are present in the result."""
        result = validate_lead({"email": "bad", "phone": "bad", "website": "bad"})
        assert isinstance(result.email_details, dict)
        assert isinstance(result.phone_details, dict)
        assert isinstance(result.website_details, dict)

    def test_lead_validation_model_fields(self):
        """LeadValidation has all documented fields."""
        model = LeadValidation()
        assert hasattr(model, "email_valid")
        assert hasattr(model, "phone_valid")
        assert hasattr(model, "website_active")
        assert hasattr(model, "data_completeness")
        assert hasattr(model, "email_details")
        assert hasattr(model, "phone_details")
        assert hasattr(model, "website_details")
