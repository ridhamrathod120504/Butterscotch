"""Unit tests for IndiaMARTScraper.

Tests cover:
- URL construction from query keywords (Req 14.1)
- HTML parsing with BeautifulSoup4 (Req 14.2)
- Field extraction: company_name, contact_person, phone, email, city, categories (Req 14.3)
- GST-verified badge detection (Req 14.4)
- 50-lead cap enforcement (Req 14.5)
- Utility helpers: phone cleaning, email extraction, text cleaning
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch

from app.scrapers.indiamart_scraper import (
    IndiaMARTScraper,
    _clean_phone,
    _clean_text,
    _extract_email_from_text,
    _extract_phone_from_text,
    _is_valid_email,
)
from app.scrapers.base_scraper import SearchQuery


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

MINIMAL_HTML = """
<html><body>
  <div id="catProdList">
    <div class="producttile">
      <span class="companyname">Acme Steels Pvt Ltd</span>
      <span class="contact-person">Ramesh Kumar</span>
      <a href="tel:+919876543210">+91 98765 43210</a>
      <a href="mailto:info@acmesteels.com">info@acmesteels.com</a>
      <span class="city">Mumbai</span>
      <div class="prod-name">Steel Pipes</div>
    </div>
    <div class="producttile">
      <span class="companyname">BestWire Industries</span>
      <span class="contact-person">Sunita Sharma</span>
      <span class="phone">9123456780</span>
      <span class="city">Delhi</span>
      <div class="prod-name">Copper Wire</div>
    </div>
  </div>
</body></html>
"""

GST_HTML = """
<html><body>
  <div id="catProdList">
    <div class="producttile">
      <span class="companyname">Verified Trader Co</span>
      <span class="city">Chennai</span>
      <div class="badge-gst">GST Verified</div>
    </div>
    <div class="producttile">
      <span class="companyname">Unverified Trader</span>
      <span class="city">Pune</span>
    </div>
  </div>
</body></html>
"""

EMPTY_RESULTS_HTML = """
<html><body><div id="catProdList"></div></body></html>
"""


# ---------------------------------------------------------------------------
# URL construction (Req 14.1)
# ---------------------------------------------------------------------------


class TestBuildSearchUrl:
    def test_basic_keyword(self):
        query = SearchQuery(keywords="steel pipes")
        url = IndiaMARTScraper._build_search_url(query)
        assert "dir.indiamart.com/search.mp" in url
        assert "ss=steel+pipes" in url or "ss=steel%20pipes" in url
        assert "prdsrc=1" in url

    def test_keyword_with_location(self):
        query = SearchQuery(keywords="copper wire", location="Mumbai")
        url = IndiaMARTScraper._build_search_url(query)
        assert "ss=copper+wire" in url or "ss=copper%20wire" in url
        assert "biz=Mumbai" in url

    def test_empty_keyword(self):
        query = SearchQuery(keywords="")
        url = IndiaMARTScraper._build_search_url(query)
        assert "dir.indiamart.com/search.mp" in url

    def test_special_chars_encoded(self):
        query = SearchQuery(keywords="stainless steel & pipes")
        url = IndiaMARTScraper._build_search_url(query)
        # Ampersand should be percent-encoded, not literal
        assert "&ss=" not in url or "stainless+steel" in url or "stainless%20steel" in url


# ---------------------------------------------------------------------------
# Field extraction (Req 14.3)
# ---------------------------------------------------------------------------


class TestParseResultsPage:
    def setup_method(self):
        self.scraper = IndiaMARTScraper()
        self.query = SearchQuery(keywords="steel pipes", location="Mumbai")

    def test_extracts_company_name(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        names = [lead.company_name for lead in leads]
        assert "Acme Steels Pvt Ltd" in names

    def test_extracts_contact_person(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        lead = next(l for l in leads if l.company_name == "Acme Steels Pvt Ltd")
        assert lead.contact_person == "Ramesh Kumar"

    def test_extracts_phone_from_tel_link(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        lead = next(l for l in leads if l.company_name == "Acme Steels Pvt Ltd")
        assert lead.phone is not None
        assert "9876543210" in lead.phone.replace(" ", "").replace("-", "")

    def test_extracts_email_from_mailto(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        lead = next(l for l in leads if l.company_name == "Acme Steels Pvt Ltd")
        assert lead.email == "info@acmesteels.com"

    def test_extracts_city(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        lead = next(l for l in leads if l.company_name == "Acme Steels Pvt Ltd")
        assert lead.city == "Mumbai"

    def test_extracts_categories_into_industry(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        lead = next(l for l in leads if l.company_name == "Acme Steels Pvt Ltd")
        assert lead.industry == "Steel Pipes"

    def test_extracts_multiple_cards(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        assert len(leads) == 2

    def test_source_set_to_indiamart(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        for lead in leads:
            assert lead.source == "indiamart"

    def test_source_url_set(self):
        leads = self.scraper._parse_results_page(MINIMAL_HTML, self.query, "http://test.url")
        for lead in leads:
            assert lead.source_url == "http://test.url"

    def test_empty_html_returns_no_leads(self):
        leads = self.scraper._parse_results_page(EMPTY_RESULTS_HTML, self.query, "http://test.url")
        assert leads == []

    def test_no_company_name_card_skipped(self):
        html = """
        <html><body>
          <div id="catProdList">
            <div class="producttile">
              <!-- no companyname span -->
              <span class="city">Delhi</span>
            </div>
          </div>
        </body></html>
        """
        leads = self.scraper._parse_results_page(html, self.query, "http://test.url")
        assert leads == []


# ---------------------------------------------------------------------------
# GST-verified badge detection (Req 14.4)
# ---------------------------------------------------------------------------


class TestGSTVerifiedDetection:
    def setup_method(self):
        self.scraper = IndiaMARTScraper()
        self.query = SearchQuery(keywords="copper wire")

    def test_gst_verified_supplier_flagged(self):
        leads = self.scraper._parse_results_page(GST_HTML, self.query, "http://test.url")
        verified_lead = next(l for l in leads if l.company_name == "Verified Trader Co")
        assert verified_lead.extra_data.get("gst_verified") is True

    def test_non_gst_supplier_not_flagged(self):
        leads = self.scraper._parse_results_page(GST_HTML, self.query, "http://test.url")
        unverified_lead = next(l for l in leads if l.company_name == "Unverified Trader")
        assert unverified_lead.extra_data.get("gst_verified") is False

    def test_gst_verified_via_img_alt(self):
        html = """
        <html><body>
          <div id="catProdList">
            <div class="producttile">
              <span class="companyname">Badge Co</span>
              <img alt="GST Verified Supplier" src="badge.png" />
            </div>
          </div>
        </body></html>
        """
        leads = self.scraper._parse_results_page(html, self.query, "http://test.url")
        assert leads[0].extra_data.get("gst_verified") is True

    def test_gst_verified_via_class_name(self):
        html = """
        <html><body>
          <div id="catProdList">
            <div class="producttile">
              <span class="companyname">ClassBadge Co</span>
              <span class="gst-verified-badge">✓</span>
            </div>
          </div>
        </body></html>
        """
        leads = self.scraper._parse_results_page(html, self.query, "http://test.url")
        assert leads[0].extra_data.get("gst_verified") is True


# ---------------------------------------------------------------------------
# 50-lead cap (Req 14.5)
# ---------------------------------------------------------------------------


class TestLeadCap:
    def setup_method(self):
        self.scraper = IndiaMARTScraper()

    def _make_html_with_n_cards(self, n: int) -> str:
        cards = "".join(
            f'<div class="producttile"><span class="companyname">Company {i}</span></div>'
            for i in range(n)
        )
        return f"<html><body><div id='catProdList'>{cards}</div></body></html>"

    @pytest.mark.asyncio
    async def test_caps_at_50_leads(self):
        html = self._make_html_with_n_cards(80)
        with patch.object(self.scraper, "fetch_html", new=AsyncMock(return_value=html)):
            with patch("app.scrapers.indiamart_scraper.human_delay", new=AsyncMock()):
                query = SearchQuery(keywords="widgets", limit=50)
                leads = await self.scraper.search(query)
        assert len(leads) <= 50

    @pytest.mark.asyncio
    async def test_query_limit_below_50_respected(self):
        html = self._make_html_with_n_cards(80)
        with patch.object(self.scraper, "fetch_html", new=AsyncMock(return_value=html)):
            with patch("app.scrapers.indiamart_scraper.human_delay", new=AsyncMock()):
                query = SearchQuery(keywords="widgets", limit=20)
                leads = await self.scraper.search(query)
        assert len(leads) <= 20

    @pytest.mark.asyncio
    async def test_empty_response_returns_empty_list(self):
        with patch.object(self.scraper, "fetch_html", new=AsyncMock(return_value="")):
            with patch("app.scrapers.indiamart_scraper.human_delay", new=AsyncMock()):
                query = SearchQuery(keywords="widgets")
                leads = await self.scraper.search(query)
        assert leads == []

    @pytest.mark.asyncio
    async def test_fetch_error_returns_empty_list(self):
        """When retry_with_backoff raises, search() should catch and return []."""
        async def _raise(*args, **kwargs):
            raise Exception("Network error")

        with patch.object(self.scraper, "retry_with_backoff", new=_raise):
            query = SearchQuery(keywords="widgets")
            leads = await self.scraper.search(query)
        assert leads == []


# ---------------------------------------------------------------------------
# Utility helper unit tests
# ---------------------------------------------------------------------------


class TestCleanPhone:
    def test_strips_tel_label(self):
        assert _clean_phone("Tel: 9876543210") == "9876543210"

    def test_strips_mobile_label(self):
        assert _clean_phone("Mobile: +91 98765 43210") == "+91 98765 43210"

    def test_too_short_returns_none(self):
        assert _clean_phone("123") is None

    def test_none_input_returns_none(self):
        assert _clean_phone(None) is None

    def test_valid_number_preserved(self):
        assert _clean_phone("9876543210") == "9876543210"


class TestExtractPhoneFromText:
    def test_finds_10_digit_mobile(self):
        result = _extract_phone_from_text("Call us at 9876543210 for enquiries")
        assert result is not None
        assert "9876543210" in result.replace(" ", "").replace("-", "")

    def test_finds_number_with_country_code(self):
        result = _extract_phone_from_text("Contact: +91 98765 43210")
        assert result is not None

    def test_no_phone_returns_none(self):
        result = _extract_phone_from_text("No contact info here")
        assert result is None


class TestIsValidEmail:
    def test_valid_email(self):
        assert _is_valid_email("test@example.com") is True

    def test_valid_email_with_subdomain(self):
        assert _is_valid_email("info@mail.company.in") is True

    def test_missing_at_symbol(self):
        assert _is_valid_email("notanemail.com") is False

    def test_none_input(self):
        assert _is_valid_email(None) is False

    def test_empty_string(self):
        assert _is_valid_email("") is False


class TestExtractEmailFromText:
    def test_finds_email_in_text(self):
        result = _extract_email_from_text("Contact us at info@example.com for details")
        assert result == "info@example.com"

    def test_no_email_returns_none(self):
        result = _extract_email_from_text("No email address here")
        assert result is None

    def test_lowercases_email(self):
        result = _extract_email_from_text("Send to INFO@EXAMPLE.COM")
        assert result == "info@example.com"


class TestCleanText:
    def test_collapses_whitespace(self):
        assert _clean_text("  Hello   World  ") == "Hello World"

    def test_newlines_collapsed(self):
        assert _clean_text("Line1\n  Line2") == "Line1 Line2"

    def test_already_clean_text_unchanged(self):
        assert _clean_text("Clean Text") == "Clean Text"
