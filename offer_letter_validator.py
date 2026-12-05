"""Offer letter PDF extraction and format/branding validation."""

import io
import re
from pathlib import Path
from typing import Dict, Union
from urllib.parse import urlparse


def _extract_domain(url_or_email: str) -> str:
    val = (url_or_email or "").strip().lower()
    if not val:
        return ""
    if "@" in val:
        return val.split("@", 1)[1].strip()
    if not val.startswith(("http://", "https://")):
        val = "https://" + val
    return urlparse(val).netloc.split(":")[0].removeprefix("www.")


def _read_pdf_bytes(pdf_source: Union[bytes, str, Path]) -> bytes:
    if isinstance(pdf_source, (str, Path)):
        return Path(pdf_source).read_bytes()
    return bytes(pdf_source)


def validate_offer_letter_pdf(
    pdf_source: Union[bytes, str, Path],
    expected_website: str = "",
    company_name: str = "",
) -> Dict:
    """Extract text from PDF and check letterhead/branding, signature/date format, and domain match."""
    raw_bytes = _read_pdf_bytes(pdf_source)
    extracted_text = ""
    has_embedded_images = False

    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        pages_text = []
        for page in reader.pages[:5]:
            pages_text.append(page.extract_text() or "")
            resources = page.get("/Resources") or {}
            if hasattr(resources, "get") and resources.get("/XObject"):
                has_embedded_images = True
        extracted_text = "\n".join(pages_text).strip()
    except Exception:
        try:
            import pdfplumber  # type: ignore

            with pdfplumber.open(io.BytesIO(raw_bytes)) as pdf:
                extracted_text = "\n".join((p.extract_text() or "") for p in pdf.pages[:5]).strip()
        except Exception as exc:
            return {
                "valid_format": False,
                "has_branding": False,
                "domain_match": False,
                "extracted_text": f"[PDF read error: {exc}]",
            }

    lower = extracted_text.lower()
    has_header = bool(
        re.search(
            r"\b(offer\s+of\s+employment|offer\s+letter|appointment\s+letter|human\s+resources|"
            r"corporation|private\s+limited|pvt\.?\s*ltd\.?|inc\.?|technologies|labs)\b",
            lower,
        )
    )
    has_branding = has_embedded_images or has_header or (
        bool(company_name.strip()) and company_name.strip().lower() in lower
    )

    has_signature = bool(
        re.search(
            r"\b(sincerely|regards|authorized\s+signatory|hr\s+manager|talent\s+acquisition|signed\s+by)\b",
            lower,
        )
    )
    has_date = bool(
        re.search(
            r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|"
            r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b",
            lower,
        )
    )
    valid_format = bool(extracted_text) and (has_signature or has_date or has_header)

    expected_domain = _extract_domain(expected_website)
    found_domains = {_extract_domain(m) for m in re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", extracted_text)}
    found_domains |= {_extract_domain(m) for m in re.findall(r"https?://[^\s|]+", extracted_text)}
    found_domains.discard("")

    if expected_domain and found_domains:
        domain_match = any(d == expected_domain or d.endswith("." + expected_domain) for d in found_domains)
    elif expected_domain:
        domain_match = expected_domain in lower
    else:
        domain_match = len(found_domains) > 0

    return {
        "valid_format": valid_format,
        "has_branding": has_branding,
        "domain_match": domain_match,
        "extracted_text": extracted_text,
    }
