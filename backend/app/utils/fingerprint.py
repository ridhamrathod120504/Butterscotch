"""Lead fingerprinting and deduplication utilities.

Generates deterministic MD5 fingerprints from normalized company names and phone
numbers, and deduplicates lead batches both internally and against existing CRM
records in the database.

Requirements covered: 11.10, 11.11, 18.1, 18.2, 18.3, 18.4
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]")
_NON_DIGIT_RE = re.compile(r"\D")
_SUFFIX_RE = re.compile(r"(?:pvt|ltd|llc|inc|corp|llp|limited|private)$")

_DB_IN_CHUNK_SIZE = 100


def normalize_company_name(company_name: str | None) -> str:
    """Normalize a company name for fingerprinting. Req 18.2.

    Converts to lowercase, strips all non-alphanumeric characters, and
    repeatedly removes trailing corporate suffixes so that normalization is
    idempotent.
    """
    if not company_name:
        return ""

    normalized = _NON_ALNUM_RE.sub("", company_name.lower())
    while normalized:
        stripped = _SUFFIX_RE.sub("", normalized)
        if stripped == normalized:
            break
        normalized = stripped
    return normalized


def normalize_phone(phone: str | None) -> str:
    """Normalize a phone number to its last 10 digits."""
    if not phone:
        return ""
    digits = _NON_DIGIT_RE.sub("", phone)
    return digits[-10:]


def _extract_name_and_phone(
    lead_or_name: Any,
    phone: str | None = None,
) -> tuple[str | None, str | None]:
    """Extract (company_name, phone) from a lead object/dict or direct strings."""
    if isinstance(lead_or_name, str) or lead_or_name is None:
        return lead_or_name, phone
    if isinstance(lead_or_name, dict):
        return lead_or_name.get("company_name"), lead_or_name.get("phone")
    return (
        getattr(lead_or_name, "company_name", None),
        getattr(lead_or_name, "phone", None),
    )


def generate_fingerprint(
    lead_or_name: Any,
    phone: str | None = None,
) -> str:
    """Generate a deterministic MD5 fingerprint from company name and phone. Req 18.1.

    Accepts either:
    - a lead dict or object with ``company_name`` and ``phone`` fields, or
    - ``company_name`` and ``phone`` strings directly.
    """
    raw_name, raw_phone = _extract_name_and_phone(lead_or_name, phone)
    norm_name = normalize_company_name(raw_name)
    norm_phone = normalize_phone(raw_phone)
    combined = f"{norm_name}:{norm_phone}"
    return hashlib.md5(combined.encode("utf-8")).hexdigest()


def _fetch_existing_fingerprints(
    db: Any,
    business_id: str,
    fingerprints: list[str],
) -> set[str]:
    """Query the database for any fingerprints that already exist for *business_id*."""
    if db is None or not fingerprints:
        return set()

    existing: set[str] = set()
    client = getattr(db, "client", None)

    if client is not None:
        try:
            for idx in range(0, len(fingerprints), _DB_IN_CHUNK_SIZE):
                chunk = fingerprints[idx : idx + _DB_IN_CHUNK_SIZE]
                response = (
                    client.table("leads")
                    .select("fingerprint")
                    .eq("business_id", business_id)
                    .in_("fingerprint", chunk)
                    .execute()
                )
                for row in response.data or []:
                    fp = row.get("fingerprint")
                    if fp:
                        existing.add(fp)
            return existing
        except Exception as exc:
            logger.error(
                "Failed batch fingerprint lookup for business_id=%s: %s",
                business_id,
                exc,
            )

    check_fn = getattr(db, "check_lead_exists", None)
    if callable(check_fn):
        for fp in fingerprints:
            try:
                if check_fn(business_id, fp):
                    existing.add(fp)
            except Exception as exc:
                logger.error(
                    "Failed check_lead_exists for business_id=%s fp=%s: %s",
                    business_id,
                    fp,
                    exc,
                )

    return existing


def _attach_fingerprint(lead: Any, fingerprint: str) -> None:
    """Attach the computed fingerprint to a lead dict or object when possible."""
    if isinstance(lead, dict):
        lead["fingerprint"] = fingerprint
    else:
        try:
            setattr(lead, "fingerprint", fingerprint)
        except AttributeError:
            pass


def deduplicate_leads(
    new_leads: list[Any],
    business_id: str,
    db: Any = None,
) -> list[Any]:
    """Remove duplicate leads within *new_leads* and against existing DB leads.

    Requirements: 11.10, 11.11, 18.3, 18.4
    """
    if not new_leads:
        return []

    seen_in_batch: set[str] = set()
    batch_unique: list[tuple[Any, str]] = []

    for lead in new_leads:
        fp = generate_fingerprint(lead)
        if fp not in seen_in_batch:
            seen_in_batch.add(fp)
            batch_unique.append((lead, fp))

    existing_fingerprints = _fetch_existing_fingerprints(
        db=db,
        business_id=business_id,
        fingerprints=[fp for _, fp in batch_unique],
    )

    unique_leads: list[Any] = []
    for lead, fp in batch_unique:
        if fp in existing_fingerprints:
            continue
        _attach_fingerprint(lead, fp)
        unique_leads.append(lead)

    logger.info(
        "deduplicate_leads: kept %d / %d leads for business_id=%s",
        len(unique_leads),
        len(new_leads),
        business_id,
    )
    return unique_leads
