"""Crustdata Company Enrichment API client with graceful fallback."""

import os
from typing import Dict
from urllib.parse import urlparse
import requests

from clients.mock_data import get_mock_crustdata

CRUSTDATA_URL = "https://api.crustdata.com/company/enrich"
CRUSTDATA_API_VERSION = "2025-11-01"
_SESSION = requests.Session()


def _clean_domain(website: str) -> str:
    value = (website or "").strip().lower()
    if not value:
        return ""
    if not value.startswith(("http://", "https://")):
        value = "https://" + value
    return urlparse(value).netloc.split(":")[0].removeprefix("www.")


def fetch_company_data(company_name: str, website: str = "") -> Dict:
    """Fetch company firmographics from Crustdata, or fall back safely."""
    use_mock = os.getenv("USE_MOCK_DATA", "false").lower() == "true"
    api_key = os.getenv("CRUSTDATA_API_KEY", "").strip()

    if use_mock or not api_key or api_key == "your_crustdata_api_key_here":
        data = get_mock_crustdata(company_name, website)
        data["status"] = "mock"
        data["note"] = "Mock Crustdata profile (USE_MOCK_DATA=true or API key not set)."
        return data

    domain = _clean_domain(website)
    payload: Dict = {"fields": ["basic_info", "headcount", "funding"]}
    if domain:
        payload["domains"] = [domain]
    else:
        payload["names"] = [company_name]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "x-api-version": CRUSTDATA_API_VERSION,
    }

    try:
        resp = _SESSION.post(CRUSTDATA_URL, headers=headers, json=payload, timeout=3.5)
        resp.raise_for_status()
        raw = resp.json()

        # Crustdata returns a list of match wrappers: raw[0]["matches"][0]["company_data"]
        top_item = raw[0] if isinstance(raw, list) and raw else (raw if isinstance(raw, dict) else {})
        matches = top_item.get("matches") if isinstance(top_item, dict) else None
        if isinstance(matches, list) and matches:
            record = matches[0].get("company_data", {})
        else:
            record = top_item if isinstance(top_item, dict) else {}

        if not record or record.get("error") or (isinstance(matches, list) and len(matches) == 0):
            return {
                "found": False,
                "name": company_name,
                "headcount": None,
                "founded_year": None,
                "funding": None,
                "leadership": [],
                "location": None,
                "source": "crustdata_not_found",
                "status": "live",
                "note": "Live Crustdata lookup returned no matching company.",
            }

        basic = record.get("basic_info", record)
        headcount_obj = record.get("headcount", {})
        funding_obj = record.get("funding", {})

        headcount = (
            headcount_obj.get("total")
            if isinstance(headcount_obj, dict)
            else record.get("headcount")
        )
        funding = (
            funding_obj.get("total_funding") or funding_obj.get("last_funding_round")
            if isinstance(funding_obj, dict)
            else record.get("funding")
        )
        location = (
            basic.get("hq_location")
            or basic.get("location")
            or (headcount_obj.get("largest_headcount_country") if isinstance(headcount_obj, dict) else None)
        )

        return {
            "found": True,
            "name": basic.get("name") or company_name,
            "headcount": headcount,
            "founded_year": basic.get("founded_year") or basic.get("year_founded"),
            "funding": funding,
            "leadership": basic.get("founders") or basic.get("leadership") or [],
            "location": location,
            "source": "crustdata_live",
            "status": "live",
            "note": "Live Crustdata company enrichment.",
        }
    except Exception as exc:
        return {
            "found": False,
            "name": company_name,
            "headcount": None,
            "founded_year": None,
            "funding": None,
            "leadership": [],
            "location": None,
            "source": "crustdata_error",
            "status": "failed",
            "note": f"Crustdata API call failed ({type(exc).__name__}); no live company data available.",
        }
