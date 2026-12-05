"""Olostep Search + Scrape API client with graceful fallback."""

import os
from typing import Dict, List
from urllib.parse import urlparse
import requests

from clients.mock_data import get_mock_olostep

OLOSTEP_SEARCH_URL = "https://api.olostep.com/v1/searches"


def _clean_domain(website: str) -> str:
    value = (website or "").strip().lower()
    if not value:
        return ""
    if not value.startswith(("http://", "https://")):
        value = "https://" + value
    return urlparse(value).netloc.split(":")[0].removeprefix("www.")


def _run_search(api_key: str, query: str, limit: int = 3, include_domains: List[str] | None = None) -> List[Dict]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload: Dict = {
        "query": query,
        "limit": limit,
        "scrape_options": {"formats": ["markdown"], "timeout": 20},
    }
    if include_domains:
        payload["include_domains"] = include_domains

    resp = requests.post(OLOSTEP_SEARCH_URL, headers=headers, json=payload, timeout=25)
    resp.raise_for_status()
    data = resp.json()
    result_obj = data.get("result") if isinstance(data.get("result"), dict) else {}
    links = data.get("links") or result_obj.get("links") or data.get("results") or []

    cleaned: List[Dict] = []
    for item in links[:limit]:
        md = (item.get("markdown_content") or item.get("description") or item.get("snippet") or "").strip()
        cleaned.append(
            {
                "title": item.get("title") or "Web Result",
                "url": item.get("url") or "",
                "snippet": md[:500] if md else "No text extracted.",
            }
        )
    return cleaned


def fetch_web_evidence(company_name: str, website: str = "") -> Dict:
    """Scrape company site/careers and search scam/fraud reviews & news via Olostep."""
    use_mock = os.getenv("USE_MOCK_DATA", "false").lower() == "true"
    api_key = os.getenv("OLOSTEP_API_KEY", "").strip()

    if use_mock or not api_key or api_key == "your_olostep_api_key_here":
        data = get_mock_olostep(company_name, website)
        data["status"] = "mock"
        data["note"] = "Mock Olostep web evidence (USE_MOCK_DATA=true or API key not set)."
        return data

    results: List[Dict] = []
    website_summary = ""
    domain = _clean_domain(website)

    try:
        if domain:
            site_hits = _run_search(
                api_key,
                query=f"{company_name} careers about",
                limit=2,
                include_domains=[domain],
            )
            results.extend(site_hits)
            if site_hits:
                website_summary = site_hits[0]["snippet"]

        scam_hits = _run_search(api_key, query=f"{company_name} reviews scam fraud", limit=3)
        news_hits = _run_search(api_key, query=f"{company_name} news", limit=2)
        results.extend(scam_hits)
        results.extend(news_hits)

        return {
            "found": len(results) > 0,
            "website_summary": website_summary,
            "search_results": results,
            "source": "olostep_live",
            "status": "live",
            "note": f"Live Olostep search returned {len(results)} result(s).",
        }
    except Exception as exc:
        return {
            "found": False,
            "website_summary": "",
            "search_results": [],
            "source": "olostep_error",
            "status": "failed",
            "note": f"Olostep API call failed ({type(exc).__name__}); no live web evidence available.",
        }
