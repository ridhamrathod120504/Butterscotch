"""Lead validation service.

Validates email, phone, and website fields for a lead record and computes
data completeness.

Requirements covered: 16.1, 16.2, 16.3, 16.4, 16.5, 16.6, 16.7, 16.8, 16.9
"""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Disposable email domain blocklist (Req 16.2)
# Covers major international and Indian-specific disposable services.
# ---------------------------------------------------------------------------

DISPOSABLE_DOMAINS: frozenset[str] = frozenset(
    {
        # International
        "tempmail.com",
        "guerrillamail.com",
        "10minutemail.com",
        "mailinator.com",
        "throwaway.email",
        "sharklasers.com",
        "guerrillamailblock.com",
        "grr.la",
        "guerrillamail.info",
        "guerrillamail.biz",
        "guerrillamail.de",
        "guerrillamail.net",
        "guerrillamail.org",
        "spam4.me",
        "yopmail.com",
        "yopmail.fr",
        "cool.fr.nf",
        "jetable.fr.nf",
        "nospam.ze.tc",
        "nomail.xl.cx",
        "mega.zik.dj",
        "speed.1s.fr",
        "courriel.fr.nf",
        "moncourrier.fr.nf",
        "monemail.fr.nf",
        "monmail.fr.nf",
        "trashmail.com",
        "trashmail.me",
        "trashmail.net",
        "trashmail.org",
        "trashmail.at",
        "trashmail.io",
        "trashmail.xyz",
        "dispostable.com",
        "mailnull.com",
        "maildrop.cc",
        "mailnesia.com",
        "discard.email",
        "discardmail.com",
        "discardmail.de",
        "spamgourmet.com",
        "spamgourmet.net",
        "spamgourmet.org",
        "tempr.email",
        "temp-mail.org",
        "fakeinbox.com",
        "mailtemp.info",
        "tempinbox.com",
        "getairmail.com",
        "filzmail.com",
        "spamherelots.com",
        "binkmail.com",
        "bobmail.info",
        "chammy.info",
        "devnullmail.com",
        "discard.email",
        "dump-email.info",
        "emailondeck.com",
        "emailsensei.com",
        "emailtemporanea.net",
        "emailto.de",
        "emailwarden.com",
        "enterto.com",
        "eziclean.com",
        "fast-email.com",
        "fast-mail.fr",
        "fastem.com",
        "fastemail.us",
        "fastemailer.com",
        "fastest.cc",
        "fastimap.com",
        "fivemail.de",
        "fleckens.hu",
        "frapmail.com",
        "garbagemail.org",
        "getonemail.com",
        "girlsundertheinfluence.com",
        "gishpuppy.com",
        "gsrv.co.uk",
        "hat-geld.de",
        "herp.in",
        "hidemail.de",
        "hidzz.com",
        "hmamail.com",
        "hopemail.biz",
        "ieatspam.eu",
        "ieatspam.info",
        "ihateyoualot.info",
        "imails.info",
        "inboxbear.com",
        "inoutmail.de",
        "inoutmail.eu",
        "inoutmail.info",
        "inoutmail.net",
        "insorg-mail.info",
        "instant-mail.de",
        "ipoo.org",
        "irish2me.com",
        "iwi.net",
        # Indian-specific disposable services
        "indiatemp.com",
        "tempmail.in",
        "disposable.in",
        "fakeindia.in",
        "spambox.in",
        "trashmail.in",
        "mailtemp.in",
        "tempinbox.in",
        "yopmail.in",
        "guerrillamail.in",
        "dispostable.in",
    }
)

# Public (consumer) email domains — not disposable, but not business domains
PUBLIC_DOMAINS: frozenset[str] = frozenset(
    {
        "gmail.com",
        "yahoo.com",
        "yahoo.in",
        "yahoo.co.in",
        "hotmail.com",
        "outlook.com",
        "outlook.in",
        "rediffmail.com",
        "ymail.com",
        "live.com",
        "live.in",
        "icloud.com",
        "me.com",
        "mac.com",
        "protonmail.com",
        "protonmail.ch",
        "pm.me",
        "tutanota.com",
        "zoho.com",
    }
)

# Fields considered when computing data completeness (Req 16.9)
_COMPLETENESS_FIELDS: tuple[str, ...] = (
    "company_name",
    "contact_person_name",
    "email",
    "phone",
    "website",
    "linkedin_url",
    "address",
    "city",
    "state",
    "industry",
    "company_size",
)

# ---------------------------------------------------------------------------
# Email validation (Req 16.1, 16.2, 16.7)
# ---------------------------------------------------------------------------


def validate_email_address(email: str | None) -> dict[str, Any]:
    """Validate an email address for format, disposability, and MX records.

    Returns a dict with keys:
      - ``valid`` (bool): overall validity (format OK, not disposable, MX found)
      - ``format_valid`` (bool): passes basic format check
      - ``domain_valid`` (bool): domain has MX records (or True if DNS unavailable)
      - ``disposable`` (bool): domain is on the disposable blocklist
      - ``business_domain`` (bool): domain is not a public consumer service
    """
    result: dict[str, Any] = {
        "valid": False,
        "format_valid": False,
        "domain_valid": False,
        "disposable": False,
        "business_domain": False,
    }

    if not email or not isinstance(email, str):
        return result

    email = email.strip().lower()

    # --- Format check (Req 16.1) ---
    # Try email-validator first; fall back to a simple regex.
    try:
        from email_validator import EmailNotValidError, validate_email as _validate_email  # noqa: PLC0415

        validated = _validate_email(email, check_deliverability=False)
        email = validated.normalized.lower()
        result["format_valid"] = True
    except ImportError:
        # Fallback regex: local@domain.tld
        _BASIC_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
        if _BASIC_RE.match(email):
            result["format_valid"] = True
        else:
            return result
    except Exception:  # EmailNotValidError or unexpected
        return result

    # --- Disposable check (Req 16.2) ---
    domain = email.split("@", 1)[1]
    if domain in DISPOSABLE_DOMAINS:
        result["disposable"] = True
        # disposable → not valid; return early
        return result

    # --- Business-domain flag ---
    result["business_domain"] = domain not in PUBLIC_DOMAINS

    # --- MX / domain check (optional; graceful fallback) ---
    domain_valid = False
    try:
        import dns.resolver  # noqa: PLC0415

        mx_records = dns.resolver.resolve(domain, "MX", lifetime=5)
        domain_valid = len(mx_records) > 0
    except ImportError:
        # dnspython not available — assume domain valid
        domain_valid = True
    except Exception:
        # DNS lookup failed (NXDOMAIN, timeout, etc.)
        domain_valid = False

    result["domain_valid"] = domain_valid
    result["valid"] = result["format_valid"] and domain_valid and not result["disposable"]
    return result


# ---------------------------------------------------------------------------
# Phone validation (Req 16.3, 16.8)
# ---------------------------------------------------------------------------

_MOBILE_RE = re.compile(r"^[6-9]\d{9}$")


def validate_indian_phone(phone: str | None) -> dict[str, Any]:
    """Validate an Indian mobile phone number.

    Strips all non-digit characters, removes the country-code prefix ``91``
    if present, then checks for a 10-digit number starting with 6–9.

    Returns a dict with keys:
      - ``valid`` (bool)
      - ``formatted`` (str | None): 10-digit string when valid
      - ``type`` (str | None): ``'mobile'`` when valid
    """
    result: dict[str, Any] = {"valid": False, "formatted": None, "type": None}

    if not phone or not isinstance(phone, str):
        return result

    digits = re.sub(r"\D", "", phone)

    # Strip country code: +91 / 91 prefix with resulting 12 digits
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]

    if _MOBILE_RE.match(digits):
        result["valid"] = True
        result["type"] = "mobile"
        result["formatted"] = digits

    return result


# ---------------------------------------------------------------------------
# Website validation (Req 16.4, 16.5, 16.6)
# ---------------------------------------------------------------------------

_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
_WEBSITE_TIMEOUT = 10.0  # seconds


def validate_website(url: str | None) -> dict[str, Any]:
    """Validate a website URL and check whether it is reachable.

    Uses an HTTP HEAD request with a 10-second timeout (Req 16.6).
    Status codes 200–299 are treated as active (Req 16.5).

    Returns a dict with keys:
      - ``active`` (bool)
      - ``status_code`` (int | None)
      - ``error`` (str | None)
    """
    result: dict[str, Any] = {"active": False, "status_code": None, "error": None}

    if not url or not isinstance(url, str):
        result["error"] = "No URL provided"
        return result

    url = url.strip()

    # Prepend scheme if missing so the regex test passes for bare domains
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url

    # --- URL format check (Req 16.4) ---
    if not _URL_RE.match(url):
        result["error"] = f"Invalid URL format: {url}"
        return result

    # --- HTTP reachability check (Req 16.4, 16.5, 16.6) ---
    try:
        with httpx.Client(timeout=_WEBSITE_TIMEOUT, follow_redirects=True) as client:
            response = client.head(url)
            result["status_code"] = response.status_code
            result["active"] = 200 <= response.status_code < 300
            if not result["active"]:
                result["error"] = f"HTTP {response.status_code}"
    except httpx.TimeoutException:
        result["error"] = "Request timed out after 10 seconds"
    except httpx.RequestError as exc:
        result["error"] = str(exc)
    except Exception as exc:
        result["error"] = str(exc)

    return result


# ---------------------------------------------------------------------------
# Data completeness (Req 16.9)
# ---------------------------------------------------------------------------


def calculate_data_completeness(lead: dict[str, Any] | object) -> int:
    """Calculate the percentage of non-null, non-empty lead fields (0–100).

    Checks ``_COMPLETENESS_FIELDS`` against the lead dict or object.
    """
    if lead is None:
        return 0

    total = len(_COMPLETENESS_FIELDS)
    filled = 0

    for field in _COMPLETENESS_FIELDS:
        if isinstance(lead, dict):
            value = lead.get(field)
        else:
            value = getattr(lead, field, None)

        if value is not None and str(value).strip() != "":
            filled += 1

    return round(filled / total * 100)


# ---------------------------------------------------------------------------
# LeadValidation Pydantic schema
# ---------------------------------------------------------------------------

from pydantic import BaseModel  # noqa: E402  (kept at module-level for clarity)


class LeadValidation(BaseModel):
    """Validation result for a single lead record.

    Requirements: 16.1–16.9
    """

    email_valid: bool = False
    phone_valid: bool = False
    website_active: bool = False
    data_completeness: int = 0  # 0-100 percentage
    email_details: dict[str, Any] = {}
    phone_details: dict[str, Any] = {}
    website_details: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def validate_lead(lead: dict[str, Any] | object) -> LeadValidation:
    """Run all validators against a lead and return a ``LeadValidation`` result.

    Accepts a plain dict or any object with the standard lead fields.

    Parameters
    ----------
    lead:
        A dict or ORM/Pydantic object representing the lead record.

    Returns
    -------
    LeadValidation
        Populated validation result with flags, details, and completeness score.
    """
    if lead is None:
        return LeadValidation()

    def _get(field: str) -> Any:
        if isinstance(lead, dict):
            return lead.get(field)
        return getattr(lead, field, None)

    # --- Email (Req 16.1, 16.2, 16.7) ---
    email_details = validate_email_address(_get("email"))
    email_valid: bool = bool(email_details.get("valid", False))

    # --- Phone (Req 16.3, 16.8) ---
    phone_details = validate_indian_phone(_get("phone"))
    phone_valid: bool = bool(phone_details.get("valid", False))

    # --- Website (Req 16.4, 16.5, 16.6) ---
    website_details = validate_website(_get("website"))
    website_active: bool = bool(website_details.get("active", False))

    # --- Data completeness (Req 16.9) ---
    completeness = calculate_data_completeness(lead)

    return LeadValidation(
        email_valid=email_valid,
        phone_valid=phone_valid,
        website_active=website_active,
        data_completeness=completeness,
        email_details=email_details,
        phone_details=phone_details,
        website_details=website_details,
    )
