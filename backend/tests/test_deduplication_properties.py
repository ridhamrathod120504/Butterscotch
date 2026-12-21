"""Property-based tests for lead fingerprinting and deduplication.

Validates: Requirements 11.10, 18.1, 18.2

Property 7: Lead Deduplication Within Batch
Property 12: Fingerprint Generation Consistency
Property 13: Company Name Normalization Idempotence
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from app.utils.fingerprint import (
    deduplicate_leads,
    generate_fingerprint,
    normalize_company_name,
)

# ---------------------------------------------------------------------------
# Shared strategies
# ---------------------------------------------------------------------------

_optional_text_st = st.one_of(st.none(), st.text(min_size=0, max_size=60))

_lead_dict_st = st.fixed_dictionaries(
    {
        "company_name": st.text(min_size=0, max_size=40),
        "phone": st.text(min_size=0, max_size=20),
    }
)


# ---------------------------------------------------------------------------
# Property 7: Lead Deduplication Within Batch
# Validates: Requirements 11.10
# ---------------------------------------------------------------------------


class TestLeadDeduplicationBatchProperties:
    """Property 7: Lead Deduplication Within Batch — Validates: Requirements 11.10"""

    @settings(max_examples=150)
    @given(leads=st.lists(_lead_dict_st, min_size=0, max_size=30))
    def test_deduplicate_removes_all_within_batch_duplicates(
        self,
        leads: list[dict[str, str]],
    ) -> None:
        """**Validates: Requirements 11.10**

        Property: for any batch of leads, deduplicate_leads() produces a list
        with strictly unique fingerprints covering the exact same set of
        fingerprints as the input batch.
        """
        result = deduplicate_leads(leads, business_id="biz-prop", db=None)
        result_fps = [generate_fingerprint(lead) for lead in result]
        input_fps = {generate_fingerprint(lead) for lead in leads}

        assert len(result) <= len(leads)
        assert len(result_fps) == len(set(result_fps))
        assert set(result_fps) == input_fps

    @settings(max_examples=100)
    @given(lead=_lead_dict_st, repeats=st.integers(min_value=1, max_value=10))
    def test_identical_leads_collapse_to_single_record(
        self,
        lead: dict[str, str],
        repeats: int,
    ) -> None:
        """**Validates: Requirements 11.10**

        Property: repeating the same lead N times in a batch yields exactly 1 lead.
        """
        batch = [dict(lead) for _ in range(repeats)]
        result = deduplicate_leads(batch, business_id="biz-prop", db=None)
        assert len(result) == 1


# ---------------------------------------------------------------------------
# Property 12: Fingerprint Generation Consistency
# Validates: Requirements 18.1
# ---------------------------------------------------------------------------


class TestFingerprintConsistencyProperties:
    """Property 12: Fingerprint Generation Consistency — Validates: Requirements 18.1"""

    @settings(max_examples=200)
    @given(company_name=_optional_text_st, phone=_optional_text_st)
    def test_fingerprint_generation_is_deterministic_md5(
        self,
        company_name: str | None,
        phone: str | None,
    ) -> None:
        """**Validates: Requirements 18.1**

        Property: generating a fingerprint multiple times for the same
        (company_name, phone) always yields the identical 32-char hex MD5.
        """
        fp1 = generate_fingerprint(company_name, phone)
        fp2 = generate_fingerprint(company_name, phone)
        fp_dict = generate_fingerprint(
            {"company_name": company_name, "phone": phone}
        )

        assert fp1 == fp2 == fp_dict
        assert len(fp1) == 32
        assert all(ch in "0123456789abcdef" for ch in fp1)


# ---------------------------------------------------------------------------
# Property 13: Company Name Normalization Idempotence
# Validates: Requirements 18.2
# ---------------------------------------------------------------------------


class TestCompanyNameNormalizationProperties:
    """Property 13: Company Name Normalization Idempotence — Validates: Requirements 18.2"""

    @settings(max_examples=200)
    @given(company_name=_optional_text_st)
    def test_normalization_is_idempotent(self, company_name: str | None) -> None:
        """**Validates: Requirements 18.2**

        Property: normalize_company_name(normalize_company_name(x)) ==
        normalize_company_name(x), and output contains only lowercase
        ASCII alphanumerics.
        """
        once = normalize_company_name(company_name)
        twice = normalize_company_name(once)

        assert once == twice
        assert once == "" or (once.isascii() and once.isalnum() and once == once.lower())
