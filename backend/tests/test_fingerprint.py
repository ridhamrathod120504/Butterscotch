"""Unit tests for lead fingerprinting and deduplication service.

Requirements: 11.10, 11.11, 18.1, 18.2, 18.3, 18.4
"""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import MagicMock

from app.utils.fingerprint import (
    deduplicate_leads,
    generate_fingerprint,
    normalize_company_name,
    normalize_phone,
)


@dataclass
class _FakeLead:
    company_name: str | None = None
    phone: str | None = None
    fingerprint: str | None = None


class TestNormalizeCompanyName:
    def test_lowercases_and_strips_special_chars(self):
        assert normalize_company_name("Acme & Co.!") == "acmeco"

    def test_removes_single_and_chained_suffixes(self):
        assert normalize_company_name("Acme Tech Pvt. Ltd.") == "acmetech"
        assert normalize_company_name("Global Solutions Corp") == "globalsolutions"
        assert normalize_company_name("Alpha LLC") == "alpha"
        assert normalize_company_name("Beta Inc.") == "beta"

    def test_handles_none_and_empty(self):
        assert normalize_company_name(None) == ""
        assert normalize_company_name("") == ""


class TestNormalizePhone:
    def test_strips_country_code_and_punctuation(self):
        assert normalize_phone("+91 98765-43210") == "9876543210"
        assert normalize_phone("09876543210") == "9876543210"

    def test_handles_none_and_empty(self):
        assert normalize_phone(None) == ""
        assert normalize_phone("") == ""


class TestGenerateFingerprint:
    def test_equivalent_names_and_phones_produce_same_hash(self):
        fp1 = generate_fingerprint("Acme Tech Pvt. Ltd.", "+91 98765-43210")
        fp2 = generate_fingerprint("ACME TECH", "9876543210")
        assert fp1 == fp2
        assert len(fp1) == 32

    def test_accepts_dict_and_object_inputs(self):
        fp_str = generate_fingerprint("Acme Corp", "9876543210")
        fp_dict = generate_fingerprint(
            {"company_name": "Acme Corp", "phone": "+919876543210"}
        )
        fp_obj = generate_fingerprint(
            _FakeLead(company_name="Acme Corp", phone="9876543210")
        )
        assert fp_str == fp_dict == fp_obj


class TestDeduplicateLeads:
    def test_removes_duplicates_within_batch_preserving_first(self):
        leads = [
            {"company_name": "Acme Pvt Ltd", "phone": "+919876543210", "source": "gmaps"},
            {"company_name": "ACME", "phone": "9876543210", "source": "justdial"},
            {"company_name": "Beta Corp", "phone": "9123456789", "source": "indiamart"},
        ]
        result = deduplicate_leads(leads, business_id="biz-1", db=None)
        assert len(result) == 2
        assert result[0]["source"] == "gmaps"
        assert result[1]["company_name"] == "Beta Corp"
        assert "fingerprint" in result[0]
        assert "fingerprint" in result[1]

    def test_skips_leads_existing_in_database_via_client(self):
        existing_fp = generate_fingerprint("Acme Corp", "9876543210")
        mock_db = MagicMock()
        mock_execute = MagicMock()
        mock_execute.data = [{"fingerprint": existing_fp}]
        (
            mock_db.client.table.return_value
            .select.return_value
            .eq.return_value
            .in_.return_value
            .execute.return_value
        ) = mock_execute

        leads = [
            _FakeLead(company_name="Acme Corp", phone="+919876543210"),
            _FakeLead(company_name="New Co", phone="9988776655"),
        ]
        result = deduplicate_leads(leads, business_id="biz-1", db=mock_db)
        assert len(result) == 1
        assert result[0].company_name == "New Co"
        assert result[0].fingerprint == generate_fingerprint("New Co", "9988776655")

    def test_skips_leads_existing_via_check_lead_exists_fallback(self):
        existing_fp = generate_fingerprint("Acme Corp", "9876543210")
        mock_db = MagicMock(spec=["check_lead_exists"])
        mock_db.check_lead_exists.side_effect = (
            lambda biz, fp: fp == existing_fp
        )

        leads = [
            {"company_name": "Acme Corp", "phone": "9876543210"},
            {"company_name": "Unique Co", "phone": "9111222333"},
        ]
        result = deduplicate_leads(leads, business_id="biz-1", db=mock_db)
        assert len(result) == 1
        assert result[0]["company_name"] == "Unique Co"

    def test_empty_batch_returns_empty_without_db_calls(self):
        mock_db = MagicMock()
        assert deduplicate_leads([], business_id="biz-1", db=mock_db) == []
        mock_db.client.table.assert_not_called()
